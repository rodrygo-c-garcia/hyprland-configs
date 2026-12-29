"""Pruebas del robot: solo la lógica, sin pantalla ni GTK."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PROGRAMA = Path(__file__).resolve().parent.parent / "rh-asistente-robot"


def cargar_programa():
    antes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        cargador = importlib.machinery.SourceFileLoader("rh_asistente_robot", str(PROGRAMA))
        modulo = importlib.util.module_from_spec(importlib.util.spec_from_loader("rh_asistente_robot", cargador))
        cargador.exec_module(modulo)
        return modulo
    finally:
        sys.dont_write_bytecode = antes


robot = cargar_programa()


class SinPantalla(unittest.TestCase):
    def test_la_logica_no_carga_gtk(self):
        codigo = (
            "import sys, importlib.machinery as m, importlib.util as u; sys.dont_write_bytecode = True\n"
            f"c = m.SourceFileLoader('r', {str(PROGRAMA)!r})\n"
            "c.exec_module(u.module_from_spec(u.spec_from_loader('r', c)))\n"
            "assert 'gi' not in sys.modules")
        self.assertEqual(subprocess.run([sys.executable, "-c", codigo], timeout=20).returncode, 0)


class Estados(unittest.TestCase):
    def setUp(self):
        self.vista = robot.Vista()
        self.ahora = 100.0

    def llegan(self, *eventos):
        for estado, datos in eventos:
            self.vista.evento({"estado": estado, **datos}, self.ahora)

    def ver(self):
        v = self.vista
        return v.cara, v.estado, v.lineas, v.secundario, v.fila

    def test_que_muestra_en_cada_estado(self):
        """Cara, etiqueta, frase principal, línea secundaria y fila de acción."""
        casos = [
            ("escuchando", {}, ("escucha", "Te escucho", ["Soltá la tecla para enviar"], "", ())),
            ("pensando", {"id": 1, "texto": ""}, ("piensa", "Pensando", [], "", ())),
            ("entendido", {"id": 1, "texto": "hola"}, ("piensa", "Entendido", ["«hola»"], "", ())),
            ("ejecutando", {"id": 1, "accion": "abrir_app"}, ("piensa", "Ejecutando", ["Abrir app"], "«hola»", ())),
            ("confirmando", {"id": 1, "accion": "suspender", "segundos": 5},
             ("pregunta", "Cuenta regresiva", ["Suspender en 5 segundos"], "«hola»", ("cancelar",))),
            ("confirmando", {"id": 1, "accion": "suspender", "segundos": 1, "texto": "Suspendo en 1 segundo"},
             ("pregunta", "Cuenta regresiva", ["Suspendo en 1 segundo"], "«hola»", ("cancelar",))),
            ("listo", {"id": 1, "texto": "Uno\nDos"}, ("bien", "Listo", ["Uno", "Dos"], "«hola»", ())),
            ("error", {"id": 1, "texto": "No."}, ("falla", "Hubo un problema", ["No."], "«hola»", ("descartar",))),
            ("error", {"id": 1, "texto": "x: cancelado", "cancelada": True},
             ("reposo", "Cancelado", ["x: cancelado"], "«hola»", ())),
            ("pensando", {"id": 2, "texto": "chau"}, ("piensa", "Pensando", ["«chau»"], "", ())),
        ]
        for estado, datos, esperado in casos:
            self.llegan((estado, datos))
            self.assertEqual(self.ver(), esperado, estado)

    def test_la_cara_nunca_va_sola(self):
        for siempre in (False, True):
            for nombre in robot.DEMOS:
                vista = robot.vista_de_demo(nombre, self.ahora, siempre)
                self.assertTrue(not vista.en_pantalla or vista.estado, nombre)
                vista.cerrar()
                self.assertTrue(not vista.en_pantalla or vista.estado, nombre)

    def test_al_escribir_la_fila_tiene_el_cuadro_y_no_pierde_el_boton(self):
        self.vista.alternar()
        self.assertEqual(self.ver(), ("reposo", "Pixel: ¿en qué te ayudo?", [], "", ("entrada",)))
        self.llegan(("confirmando", {"id": 1, "accion": "suspender", "segundos": 5}))
        self.assertEqual(self.vista.fila, ("entrada", "cancelar"))
        self.llegan(("error", {"id": 1, "texto": "No."}))
        self.assertEqual(self.vista.fila, ("entrada", "descartar"))
        self.vista.cerrar()
        self.assertEqual(self.vista.fila, ())

    def test_un_estado_nuevo_del_servicio_no_rompe_nada(self):
        self.llegan(("otro", {}))
        self.assertEqual((self.vista.cara, self.vista.estado), ("piensa", "Trabajando"))

    def test_orden_escrita_muestra_pedido_y_resultado(self):
        self.llegan(("pensando", {"id": 1, "texto": "bajá el brillo"}),
                    ("ejecutando", {"id": 1, "accion": "brillo"}),
                    ("listo", {"id": 1, "texto": "Brillo al 45 %\nVolumen al 30 %"}), ("reposo", {}))
        # El reposo que sigue no lo borra.
        self.assertEqual(self.ver(), (
            "bien", "Listo", ["Brillo al 45 %", "Volumen al 30 %"], "«bajá el brillo»", ()))
        self.assertFalse(self.vista.abierto)

    def test_orden_por_voz_muestra_lo_oido_y_se_va_sola(self):
        self.llegan(("escuchando", {}))
        self.assertTrue(self.vista.en_pantalla)
        self.llegan(("pensando", {"id": 1, "texto": ""}), ("entendido", {"id": 1, "texto": "subí el volumen"}))
        self.assertEqual(self.vista.lineas, ["«subí el volumen»"])
        self.llegan(("listo", {"id": 1, "texto": "Volumen al 80 %", "oido": "subí el volumen"}), ("reposo", {}))
        self.assertEqual((self.vista.lineas, self.vista.secundario), (["Volumen al 80 %"], "«subí el volumen»"))
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO - 0.1, False)
        self.assertTrue(self.vista.en_pantalla)
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO, False)
        self.assertFalse(self.vista.en_pantalla)
        self.assertEqual((self.vista.cara, self.vista.lineas, self.vista.secundario), ("reposo", [], ""))

    def test_no_cierra_mientras_se_lo_usa(self):
        self.llegan(("escuchando", {}), ("listo", {"id": 1, "texto": "x"}))
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO, True)
        self.assertTrue(self.vista.en_pantalla)
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO + 1, False)
        self.assertTrue(self.vista.en_pantalla)  # vuelve a contar desde que se dejó de usar
        self.vista.tic(self.ahora + 2 * robot.SEGUNDOS_RESULTADO, False)
        self.assertFalse(self.vista.en_pantalla)

    def test_lo_que_abrio_el_usuario_tambien_se_va_despues_de_la_orden(self):
        self.vista.alternar()
        self.vista.tic(self.ahora + 1000, False)
        self.assertTrue(self.vista.en_pantalla)  # sin ninguna orden queda hasta que lo cierre
        self.llegan(("escuchando", {}), ("reposo", {}))
        self.assertTrue(self.vista.abierto)      # un toque corto no se lo cierra
        self.llegan(("escuchando", {}), ("listo", {"id": 1, "texto": "x"}))
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO, False)
        self.assertFalse(self.vista.en_pantalla)

    def test_el_detalle_va_debajo_en_lugar_de_lo_oido(self):
        for estado in ("listo", "error"):  # simulada y fallida
            self.llegan((estado, {"id": 1, "oido": "hola", "texto": "Frase", "detalle": "x: correría: y"}))
            self.assertEqual((self.vista.lineas, self.vista.secundario), (["Frase"], "x: correría: y"))

    def test_en_reposo_no_esta_en_pantalla(self):
        self.assertFalse(self.vista.en_pantalla)
        self.llegan(("reposo", {}))
        self.assertFalse(self.vista.en_pantalla)

    def test_aparece_con_cualquier_orden_y_se_va_al_terminar(self):
        self.assertEqual(robot.SEGUNDOS_RESULTADO, 4)
        for eventos in (
                [("escuchando", {}), ("pensando", {"id": 1, "texto": ""})],
                [("pensando", {"id": 1, "texto": "desde la terminal"}), ("entendido", {"id": 1, "texto": "x"})],
                [("ejecutando", {"id": 1, "accion": "x"})],
                [("confirmando", {"id": 1, "accion": "x", "segundos": 5})]):
            for evento in eventos:
                self.llegan(evento)
                self.assertTrue(self.vista.en_pantalla, evento)
            self.llegan(("listo", {"id": 1, "texto": "x"}), ("reposo", {}))
            self.vista.tic(self.ahora + 3.9, False)
            self.assertTrue(self.vista.en_pantalla)
            self.vista.tic(self.ahora + 4, False)
            self.assertFalse(self.vista.en_pantalla, eventos)

    def test_toque_corto_desaparece_enseguida(self):
        self.llegan(("escuchando", {}), ("reposo", {}))
        self.assertFalse(self.vista.en_pantalla)

    def test_alternar_y_escape_esconden_todo(self):
        self.vista.alternar_con_teclado(enfocado=False)
        self.assertTrue(self.vista.en_pantalla)
        self.vista.alternar_con_teclado(enfocado=True)
        self.assertFalse(self.vista.en_pantalla)
        self.vista.alternar_con_teclado(enfocado=False)
        self.vista.escape()
        self.assertFalse(self.vista.en_pantalla)

    def test_cerrar_el_panel_con_una_orden_en_curso_deja_el_robot(self):
        self.vista.alternar()
        self.llegan(("escuchando", {}), ("pensando", {"id": 1, "texto": ""}))
        self.vista.cerrar()
        self.assertEqual((self.vista.abierto, self.vista.en_pantalla), (False, True))

    def test_siempre_visible(self):
        self.vista = robot.Vista(siempre=True)
        self.assertTrue(self.vista.en_pantalla)
        self.assertEqual(self.ver(), ("reposo", "Pixel: en espera", [], "", ()))
        self.llegan(("escuchando", {}), ("listo", {"id": 1, "texto": "x"}))
        self.vista.tic(self.ahora + 4, False)
        self.assertEqual((self.vista.en_pantalla, self.vista.estado), (True, "Pixel: en espera"))
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora)
        self.assertEqual((self.vista.en_pantalla, self.vista.estado), (True, "Sin conexión"))

    def test_pedido_escrito_con_el_cursor_puesto_no_se_cierra(self):
        self.vista.alternar()
        self.vista.enviar("otra cosa")
        self.assertEqual(self.ver(), ("piensa", "Pensando", ["«otra cosa»"], "", ("entrada",)))
        self.llegan(("listo", {"id": 2, "texto": "y"}))
        self.vista.tic(self.ahora + 100, True)
        self.assertEqual((self.vista.abierto, self.vista.fila), (True, ("entrada",)))

    def test_el_error_queda_hasta_cerrarlo_o_12_segundos(self):
        fallo = (("escuchando", {}), ("pensando", {"id": 1, "texto": ""}),
                 ("error", {"id": 1, "texto": "No hay conexión con Gemini."}), ("reposo", {}))
        self.llegan(*fallo)
        self.vista.tic(self.ahora + 11.9, False)
        self.assertTrue(self.vista.en_pantalla)
        self.assertEqual((self.vista.cara, self.vista.lineas), ("falla", ["No hay conexión con Gemini."]))
        self.vista.cerrar()
        self.assertEqual((self.vista.cara, self.vista.en_pantalla, self.vista.lineas), ("reposo", False, []))
        self.llegan(*fallo)
        self.vista.tic(self.ahora + 12, True)   # en uso: vuelve a contar los 12
        self.vista.tic(self.ahora + 23.9, False)
        self.assertTrue(self.vista.en_pantalla)
        self.vista.tic(self.ahora + 24, False)
        self.assertFalse(self.vista.en_pantalla)

    def test_microfono_que_falla_aparece(self):
        self.llegan(("error", {"texto": "No se pudo grabar."}), ("reposo", {}))
        self.assertEqual((self.vista.en_pantalla, self.vista.lineas), (True, ["No se pudo grabar."]))

    def test_lo_que_aparece_solo_no_ofrece_escribir(self):
        self.llegan(("pensando", {"id": 1, "texto": "hola"}), ("error", {"id": 1, "texto": "No entendí."}))
        self.assertEqual((self.vista.abierto, self.vista.foco, self.vista.cara), (False, None, "falla"))
        self.vista.alternar()
        self.assertEqual((self.vista.foco, self.vista.lineas), ("entrada", ["No entendí."]))

    def test_toque_corto_vuelve_a_reposo_y_cierra(self):
        self.llegan(("escuchando", {}), ("reposo", {}))
        self.assertEqual((self.vista.abierto, self.vista.cara), (False, "reposo"))

    def test_audio_por_la_terminal_tambien_aparece(self):
        self.llegan(("pensando", {"id": 1, "texto": ""}))
        self.assertTrue(self.vista.en_pantalla)

    def test_la_cuenta_no_se_puede_esconder_y_se_cancela(self):
        self.llegan(("pensando", {"id": 7, "texto": "suspendete"}))
        self.assertIsNone(self.vista.segundos)
        self.llegan(("confirmando", {"id": 7, "accion": "suspender", "segundos": 5}))
        self.assertEqual((self.vista.segundos, self.vista.ident), (5, 7))
        self.assertEqual(self.vista.escape(), "cancelar")
        self.vista.cerrar()
        self.assertEqual((self.vista.en_pantalla, self.vista.fila), (True, ("cancelar",)))
        self.llegan(("ejecutando", {"id": 7, "accion": "suspender"}))
        self.assertIsNone(self.vista.segundos)
        self.assertEqual(self.vista.fila, ())

    def test_escape_sin_cuenta_cierra(self):
        self.vista.alternar()
        self.assertEqual(self.vista.escape(), "cerrar")
        self.assertFalse(self.vista.abierto)

    def test_cancelada_se_va_sola(self):
        self.llegan(("confirmando", {"id": 1, "accion": "suspender", "segundos": 5}),
                    ("error", {"id": 1, "texto": "suspender: cancelado", "cancelada": True}), ("reposo", {}))
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO, False)
        self.assertFalse(self.vista.abierto)

    def test_con_el_panel_cerrado_el_listo_tambien_pasa(self):
        self.llegan(("pensando", {"id": 1, "texto": "x"}), ("listo", {"id": 1, "texto": "y"}))
        self.vista.tic(self.ahora + robot.SEGUNDOS_RESULTADO, False)
        self.assertEqual(self.vista.cara, "reposo")

    def test_una_orden_nueva_frena_el_cierre(self):
        self.llegan(("escuchando", {}), ("listo", {"id": 1, "texto": "x"}), ("pensando", {"id": 2, "texto": ""}))
        self.vista.tic(self.ahora + 100, False)
        self.assertTrue(self.vista.en_pantalla)

    def test_alternar(self):
        self.vista.alternar()
        self.assertEqual((self.vista.abierto, self.vista.estado), (True, "Pixel: ¿en qué te ayudo?"))
        self.vista.alternar()
        self.assertFalse(self.vista.en_pantalla)

    def test_alternar_con_el_teclado_primero_enfoca(self):
        self.assertTrue(self.vista.alternar_con_teclado(enfocado=False))  # abre
        self.assertTrue(self.vista.alternar_con_teclado(enfocado=False))  # estaba abierto sin foco
        self.assertTrue(self.vista.abierto)
        self.assertFalse(self.vista.alternar_con_teclado(enfocado=True))
        self.assertFalse(self.vista.abierto)
        self.llegan(("confirmando", {"id": 1, "accion": "suspender", "segundos": 5}))
        self.assertTrue(self.vista.alternar_con_teclado(enfocado=True))
        self.assertTrue(self.vista.abierto)  # con la cuenta en marcha no la esconde



    def test_sin_servicio(self):
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora)
        self.assertFalse(self.vista.en_pantalla)  # en reposo no molesta
        self.vista.alternar()
        self.assertEqual(self.ver(), ("falla", "Sin conexión", [robot.SIN_SERVICIO], "", ("entrada",)))
        self.vista.cerrar()
        self.assertEqual((self.vista.cara, self.vista.en_pantalla), ("falla", False))
        self.llegan(("reposo", {}))
        self.assertEqual(self.vista.cara, "reposo")

    def test_se_corta_en_medio_de_la_cuenta(self):
        self.llegan(("confirmando", {"id": 1, "accion": "suspender", "segundos": 5}))
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora)
        self.assertIsNone(self.vista.segundos)
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora + 10)  # sigue intentando: no alarga el aviso
        self.vista.tic(self.ahora + 11.9, False)
        self.assertTrue(self.vista.en_pantalla)
        self.vista.tic(self.ahora + 12, False)
        self.assertEqual((self.vista.en_pantalla, self.vista.cara), (False, "falla"))
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora + 13)
        self.assertFalse(self.vista.en_pantalla)

    def test_si_se_corta_con_un_resultado_a_la_vista_se_va_igual(self):
        for estado, segundos in (("listo", 4), ("error", 12)):
            for abre_el_usuario in (False, True):
                self.setUp()
                if abre_el_usuario:
                    self.vista.alternar()
                self.llegan(("escuchando", {}), (estado, {"id": 1, "texto": "x"}))
                self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora + 1)
                self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora + 3)
                self.vista.tic(self.ahora + segundos - 0.1, False)
                self.assertTrue(self.vista.en_pantalla)
                self.vista.tic(self.ahora + segundos, False)
                self.assertFalse(self.vista.en_pantalla, (estado, abre_el_usuario))

    def test_si_el_servicio_vuelve_antes_el_panel_tambien_se_va(self):
        self.vista.alternar()
        self.llegan(("pensando", {"id": 1, "texto": "x"}), ("listo", {"id": 1, "texto": "x"}))
        self.vista.sin_servicio(robot.SIN_SERVICIO, self.ahora + 1)
        self.llegan(("reposo", {}))
        self.assertEqual((self.vista.cara, self.vista.abierto), ("reposo", True))
        self.vista.tic(self.ahora + 4, False)
        self.assertFalse(self.vista.en_pantalla)

    def test_el_teclado_va_siempre_al_cuadro_de_texto(self):
        for nombre in robot.DEMOS:
            vista = robot.vista_de_demo(nombre, self.ahora)
            vista.alternar_con_teclado(enfocado=False)
            self.assertEqual((vista.abierto, vista.foco), (True, "entrada"), nombre)
        vista.cerrar()
        self.assertIsNone(vista.foco)



    def test_pedido_que_el_servicio_no_toma(self):
        self.vista.alternar()
        self.vista.enviar("x")
        self.vista.fallo_al_pedir("El pedido tiene que ser un texto.", self.ahora)
        self.assertEqual((self.vista.cara, self.vista.lineas), ("falla", ["El pedido tiene que ser un texto."]))
        self.vista.tic(self.ahora + 12, False)
        self.assertFalse(self.vista.en_pantalla)

    def test_nota_de_cancelar_se_ve_hasta_la_proxima_orden(self):
        self.llegan(("confirmando", {"id": 1, "accion": "suspender", "segundos": 1}),
                    ("ejecutando", {"id": 1, "accion": "suspender"}))
        self.vista.anotar("Ya había empezado.")
        self.llegan(("listo", {"id": 1, "texto": "Suspendí la PC"}))
        self.assertEqual(self.vista.lineas, ["Suspendí la PC", "Ya había empezado."])
        self.llegan(("pensando", {"id": 2, "texto": ""}))
        self.assertEqual(self.vista.lineas, [])

    def test_demo_cubre_todos_los_estados(self):
        for nombre in robot.DEMOS:
            vista = robot.vista_de_demo(nombre, self.ahora)
            self.assertEqual(vista.en_pantalla, nombre != "reposo", nombre)
            self.assertEqual(vista.abierto, nombre in ("escribir", "sin-servicio"), nombre)
        vista = robot.vista_de_demo("listo", self.ahora)
        vista.tic(self.ahora + 4, False)
        self.assertFalse(vista.en_pantalla)




class Medidas(unittest.TestCase):
    def test_tamanos_del_diseno(self):
        self.assertEqual((robot.ANCHO_ROBOT, robot.ALTO_ROBOT, robot.MARGEN, robot.ANCHO_BURBUJA), (56, 60, 10, 340))

    def test_la_burbuja_se_ajusta_al_texto_hasta_el_maximo(self):
        lleno = robot.ANCHO_BURBUJA - 2 * robot.BORDE_BURBUJA
        for natural, escribiendo, ancho in ((80, False, 80), (lleno, False, lleno), (2000, False, lleno),
                                            (80, True, lleno)):
            self.assertEqual(robot.ancho_de_texto(natural, escribiendo), ancho)

    def test_un_resultado_largo_se_recorre_adentro(self):
        maximo = robot.ALTO_TEXTO
        for natural, esperado in ((20, (20, False)), (maximo, (maximo, False)), (maximo + 1, (maximo, True)),
                                  (5000, (maximo, True))):
            self.assertEqual(robot.alto_de_texto(natural), esperado)


ARTE = robot.ARTE


def dcol(**cambios):
    valores = {"mode": "dark", "pry1": "101419", "txt1": "FFFFFF", "1xa2": "3A506B", "1xa4": "57708F",
               "1xa7": "9ABBE6", "4xa7": "9AE6DE", **cambios}
    return "".join(f'dcol_{c}="{v}"\ndcol_{c}_rgba="rgba(1,2,3,\\1)"\n' for c, v in valores.items() if v)


class Paleta(unittest.TestCase):
    def test_contraste(self):
        self.assertAlmostEqual(robot.contraste("#000000", "#ffffff"), 21)
        self.assertAlmostEqual(robot.contraste("#777777", "#777777"), 1)

    def test_toma_los_colores_del_fondo(self):
        colores = robot.armar_paleta(dcol())
        self.assertEqual(
            {c: colores[c] for c in ("fondo", "texto", "linea", "borde", "acento", "activo")},
            {"fondo": "#101419", "texto": "#ffffff", "linea": "#3a506b", "borde": "#57708f",
             "acento": "#9ae6de", "activo": "#9abbe6"})

    def test_paleta_ilegible_o_incompleta_usa_la_del_diseno(self):
        for texto in ("", "basura", dcol(pry1=""), dcol(txt1="zzzzzz"), dcol(txt1="$(rm)"),
                      dcol(pry1="777777", txt1="888888"), None):
            self.assertEqual(robot.armar_paleta(texto), ARTE)

    def test_archivo_que_no_esta(self):
        self.assertEqual(robot.leer_paleta(Path("/no/existe")), ARTE)

    def test_siempre_se_lee(self):
        """Fondos claros, oscuros e intermedios, y acentos iguales al fondo."""
        paletas = [ARTE]
        for fondo in ("000000", "101419", "4D1625", "C8A5C8", "EDE310", "F4F4F4", "FFFFFF"):
            for texto in ("FFFFFF", "0B0C0B"):
                for acento in ("9ABBE6", "4B5C7D", fondo):
                    paletas.append(robot.armar_paleta(
                        dcol(pry1=fondo, txt1=texto, **{"1xa7": acento, "4xa7": acento})))
        for colores in paletas:
            for color in ("texto", "apagado", "acento", "activo", "ambar", "rojo"):
                self.assertGreaterEqual(robot.contraste(colores[color], colores["fondo"]), 4.5, (color, colores))
            for color in ("texto", "apagado"):
                self.assertGreaterEqual(robot.contraste(colores[color], colores["campo"]), 4.5, (color, colores))
            for color in ("cara_acento", "cara_activo", "cara_ambar", "cara_rojo"):
                self.assertGreaterEqual(robot.contraste(colores[color], robot.PANTALLA), 4.5, (color, colores))
            self.assertGreaterEqual(robot.contraste(colores["ambar"], colores["sobre_ambar"]), 4.5, colores)

    def test_todos_los_valores_son_colores(self):
        for colores in (ARTE, robot.armar_paleta(dcol())):
            self.assertEqual(set(colores), set(ARTE))
            for valor in colores.values():
                self.assertRegex(valor, r"^#[0-9a-f]{6}$")


def monitor(nombre, espacio, foco=False, especial=""):
    return {"name": nombre, "focused": foco, "activeWorkspace": {"address": espacio, "id": 1, "name": espacio},
            "specialWorkspace": {"address": especial, "type": "", "name": especial}}


def cliente(espacio, completa):
    return {"workspace": {"address": espacio, "name": espacio}, "fullscreen": completa}


class Pantallas(unittest.TestCase):
    def test_eventos_de_hyprland(self):
        self.assertEqual(robot.evento_hypr("focusedmon>>HDMI-A-1,2"), ("focusedmon", "HDMI-A-1,2"))
        self.assertEqual(robot.evento_hypr("activewindow>>a>>b"), ("activewindow", "a>>b"))
        self.assertEqual(robot.evento_hypr("raro"), ("raro", ""))

    def test_cuales_obligan_a_mirar(self):
        for linea in ("focusedmon>>eDP-1,1", "fullscreen>>1", "fullscreen>>0", "workspace>>3",
                      "monitoradded>>X", "monitorremoved>>X", "closewindow>>5", "activespecial>>a,eDP-1"):
            self.assertTrue(robot.cambia_pantalla(linea), linea)
        for linea in ("activewindow>>kitty,x", "windowtitle>>5", "", "fullscreenfalso>>1", "openlayer>>x"):
            self.assertFalse(robot.cambia_pantalla(linea), linea)

    def test_monitor_con_foco(self):
        monitores = [monitor("eDP-1", "1"), monitor("HDMI-A-1", "2", foco=True)]
        self.assertEqual(robot.mirar_pantallas(monitores, []), ("HDMI-A-1", False))
        self.assertEqual(robot.mirar_pantallas([], []), (None, False))

    def test_pantalla_completa(self):
        monitores = [monitor("eDP-1", "1"), monitor("HDMI-A-1", "2", foco=True)]
        for clientes, tapado in (
                ([cliente("2", 2)], True), ([cliente("2", 3)], True),
                ([cliente("2", 1)], False),           # maximizada: la barra sigue a la vista
                ([cliente("1", 2)], False),           # en el otro monitor
                ([cliente("7", 2), cliente("2", 0)], False)):
            self.assertEqual(robot.mirar_pantallas(monitores, clientes), ("HDMI-A-1", tapado), clientes)
        especial = [monitor("eDP-1", "1", foco=True, especial="special:x")]
        self.assertEqual(robot.mirar_pantallas(especial, [cliente("special:x", 2)]), ("eDP-1", True))


class Instancias(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory(prefix="rh-robot-")
        self.addCleanup(temporal.cleanup)
        self.ruta = Path(temporal.name) / "robot.sock"
        self.llamadas = []

    def tomar(self):
        instancia = robot.Instancia(self.ruta)
        self.addCleanup(instancia.soltar)
        return instancia

    def test_la_segunda_no_entra_y_alternar_llega_a_la_primera(self):
        primera, segunda = self.tomar(), self.tomar()
        self.assertTrue(primera.tomar())
        self.assertFalse(segunda.tomar())
        primera.atender(lambda: self.llamadas.append("alternar"))
        self.assertTrue(robot.pedir_alternar(self.ruta))
        self.assertEqual(self.llamadas, ["alternar"])
        self.assertEqual(self.ruta.stat().st_mode & 0o777, 0o600)

    def test_alternar_sin_robot(self):
        self.assertFalse(robot.pedir_alternar(self.ruta))
        errores = io.StringIO()
        with mock.patch.dict(os.environ, {"RH_ASISTENTE_ROBOT_SOCKET": str(self.ruta)}), \
                contextlib.redirect_stderr(errores):
            self.assertEqual(robot.main(["--alternar"]), 1)
        self.assertIn("El robot no está en marcha", errores.getvalue())

    def test_segunda_instancia_sale_callada(self):
        self.assertTrue(self.tomar().tomar())
        entorno = {**os.environ, "RH_ASISTENTE_ROBOT_SOCKET": str(self.ruta), "WAYLAND_DISPLAY": "no-existe"}
        salida = subprocess.run([sys.executable, "-B", str(PROGRAMA)], env=entorno, capture_output=True, timeout=20)
        self.assertEqual((salida.returncode, salida.stdout, salida.stderr), (0, b"", b""))

    def test_socket_abandonado(self):
        with socket.socket(socket.AF_UNIX) as viejo:
            viejo.bind(str(self.ruta))
        self.assertTrue(self.tomar().tomar())

    def test_mensajes_raros_no_hacen_nada(self):
        primera = self.tomar()
        primera.tomar()
        primera.atender(lambda: self.llamadas.append("alternar"))
        for mensaje in (b"\n", b"hola\n", b"[1]\n", b'{"orden": "otra"}\n', b'{"orden": "alternar", "x": 1}\n'):
            with robot.conectar(self.ruta, 5) as conexion:
                conexion.sendall(mensaje)
                self.assertEqual(json.loads(conexion.makefile().readline()), {"ok": False}, mensaje)
        self.assertEqual(self.llamadas, [])


class Servicio(unittest.TestCase):
    """Un servicio falso, para ver qué le manda el robot."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory(prefix="rh-robot-")
        self.addCleanup(temporal.cleanup)
        self.ruta = Path(temporal.name) / "a.sock"

    def servir(self, *respuestas):
        self.recibido = []
        servidor = socket.socket(socket.AF_UNIX)
        self.addCleanup(servidor.close)
        servidor.bind(str(self.ruta))
        servidor.listen()

        def atender():
            conexion, _ = servidor.accept()
            with conexion, conexion.makefile("rwb") as archivo:
                self.recibido.append(json.loads(archivo.readline()))
                for respuesta in respuestas:
                    archivo.write(json.dumps(respuesta).encode() + b"\n")
        hilo = threading.Thread(target=atender, daemon=True)
        hilo.start()
        self.addCleanup(hilo.join, 5)

    def test_se_suscribe_como_robot(self):
        self.servir({"estado": "reposo"}, {"estado": "escuchando"})
        vistos = []
        self.assertEqual(robot.Suscripcion(self.ruta).seguir(vistos.append), robot.SIN_SERVICIO)
        self.assertEqual(self.recibido, [{"orden": "eventos", "cliente": "robot"}])
        self.assertEqual(vistos, [{"estado": "reposo"}, {"estado": "escuchando"}])

    def test_servicio_apagado_o_de_otra_version(self):
        self.assertEqual(robot.Suscripcion(self.ruta).seguir(self.fail), robot.SIN_SERVICIO)
        self.servir({"tipo": "resultado", "ok": False, "error": True, "texto": "Pedido mal formado."})
        self.assertIn("instalar.sh", robot.Suscripcion(self.ruta).seguir(self.fail))

    def test_avisa_cuando_lo_tapan_y_cuando_vuelve(self):
        suscripcion = robot.Suscripcion(self.ruta)
        suscripcion.mostrar(False)  # tapado desde antes de conectarse
        for vuelta in range(2):     # y al reconectarse lo repite
            servidor = socket.socket(socket.AF_UNIX)
            self.addCleanup(servidor.close)
            self.ruta.unlink(missing_ok=True)
            servidor.bind(str(self.ruta))
            servidor.listen()
            vistos = queue.Queue()
            hilo = threading.Thread(target=suscripcion.seguir, args=(vistos.put,), daemon=True)
            hilo.start()
            conexion, _ = servidor.accept()
            conexion.settimeout(5)
            with conexion, conexion.makefile("rwb") as archivo:
                self.assertEqual(json.loads(archivo.readline()), {"orden": "eventos", "cliente": "robot"})
                archivo.write(b'{"estado": "reposo"}\n')
                archivo.flush()
                self.assertEqual(json.loads(archivo.readline()), {"visible": False})
                vistos.get(timeout=5)
                suscripcion.mostrar(False)  # sin cambios: no repite
                suscripcion.mostrar(True)
                self.assertEqual(json.loads(archivo.readline()), {"visible": True})
                suscripcion.mostrar(False)
                self.assertEqual(json.loads(archivo.readline()), {"visible": False})
            hilo.join(5)
            self.assertFalse(hilo.is_alive())
        suscripcion.mostrar(True)  # sin conexión no falla

    def test_pedir(self):
        self.servir({"tipo": "recibida", "id": 1}, {"tipo": "resultado", "error": True, "ok": False, "texto": "No."})
        self.assertIsNone(robot.pedir(self.ruta, "hola", False))  # el resultado ya llega por los eventos
        self.assertEqual(self.recibido, [{"orden": "pedir", "texto": "hola", "simular": False}])

    def test_pedir_que_no_se_toma_devuelve_el_motivo(self):
        self.assertEqual(robot.pedir(self.ruta, "hola", True), robot.SIN_SERVICIO)
        self.servir({"tipo": "resultado", "ok": False, "error": True, "texto": "Pedido malo."})
        self.assertEqual(robot.pedir(self.ruta, "hola", True), "Pedido malo.")
        self.assertIs(self.recibido[0]["simular"], True)

    def test_cancelar(self):
        self.servir({"tipo": "resultado", "ok": True, "error": False, "texto": "Orden cancelada."})
        self.assertIsNone(robot.cancelar(self.ruta, 4))
        self.assertEqual(self.recibido, [{"orden": "cancelar", "id": 4}])

    def test_cancelar_tarde_devuelve_el_motivo(self):
        self.servir({"tipo": "resultado", "ok": False, "error": True, "texto": "Ya se había ejecutado."})
        self.assertEqual(robot.cancelar(self.ruta, 4), "Ya se había ejecutado.")


class Ayuda(unittest.TestCase):
    def test_ayuda(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            robot.main(["--help"])
        for opcion in ("--alternar", "--demo", "--simular", "--siempre-visible"):
            self.assertTrue(re.search(opcion, salida.getvalue()))


if __name__ == "__main__":
    unittest.main()
