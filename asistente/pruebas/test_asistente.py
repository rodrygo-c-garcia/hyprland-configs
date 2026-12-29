"""Pruebas del asistente: python3 -m unittest discover -s asistente/pruebas

Nunca llaman a la API real ni corren comandos: usan una respuesta de Gemini y un
ejecutor falsos, y carpetas temporales para el socket, el historial y la config.
"""
import base64
import contextlib
import importlib.machinery
import importlib.util
import io
import itertools
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

CARPETA = Path(__file__).resolve().parent.parent


def cargar_programa():
    """El programa no termina en .py, así que se carga a mano y sin dejar caché."""
    antes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        cargador = importlib.machinery.SourceFileLoader("rh_asistente", str(CARPETA / "rh-asistente"))
        modulo = importlib.util.module_from_spec(importlib.util.spec_from_loader("rh_asistente", cargador))
        cargador.exec_module(modulo)
        return modulo
    finally:
        sys.dont_write_bytecode = antes


rh = cargar_programa()
CLAVE = "AIza-clave-de-prueba_123"


def llamada(accion, **argumentos):
    return {"functionCall": {"name": accion, "args": argumentos}}


class GeminiFalso:
    """Devuelve lo que se le cargue y guarda lo que se le pidió."""

    def __init__(self):
        self.pedidos = []
        self.estado = 200
        self.partes = []
        self.cuerpo = None
        self.error = None
        self.demora = None

    def preparar(self):
        pass

    def enviar(self, cuerpo, clave):
        self.pedidos.append((cuerpo, clave))
        if self.demora:
            self.demora.wait(5)
        if self.error:
            raise self.error
        if self.cuerpo is not None:
            return self.estado, self.cuerpo
        return self.estado, json.dumps({"candidates": [{"content": {"parts": self.partes}}]}).encode()


def escribir_wav(ruta, segundos):
    with wave.open(str(ruta), "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(2)
        clip.setframerate(16000)
        clip.writeframes(b"\0\0" * int(16000 * segundos))


class GrabadorFalso:
    """Escribe un clip de silencio, sin micrófono ni pw-record."""

    def __init__(self):
        self.segundos = 1
        self.error = None
        self.clips = []
        self.modos = []
        self.parados = []

    def empezar(self, ruta):
        if self.error:
            raise self.error
        self.clips.append(ruta)
        self.modos.append(ruta.stat().st_mode & 0o777)
        if self.segundos is not None:
            escribir_wav(ruta, self.segundos)
        return ruta

    def terminar(self, proceso):
        self.parados.append(proceso)


class Base(unittest.TestCase):
    """Levanta el servicio en un socket temporal y le habla con el cliente real."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory(prefix="rh-asistente-")
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)
        self.apps = self.raiz / "apps"
        self.casa = self.raiz / "casa"
        for carpeta in (self.apps, self.casa, self.raiz / "config"):
            carpeta.mkdir()
        self.app("firefox", "Firefox", "Categories=Network;WebBrowser;")
        self.app("org.gnome.Calculator", "Calculator", "Name[es]=Calculadora")
        self.rutas = rh.Rutas(
            socket=self.raiz / "a.sock",
            estado=self.raiz / "estado",
            acciones=CARPETA / "acciones.toml",
            clave=self.raiz / "config" / "clave",
        )
        self.rutas.clave.write_text(CLAVE + "\n")
        self.rutas.clave.chmod(0o600)
        self.gemini = GeminiFalso()
        self.corridos = []
        self.esperas = []
        self.grabador = GrabadorFalso()
        self.avisos = []
        self.esperar_grabacion = lambda evento, segundos: evento.wait(5)
        self.fallar = {}
        pantalla = self.raiz / "backlight" / "panel"
        pantalla.mkdir(parents=True)
        (pantalla / "max_brightness").write_text("255\n")
        (pantalla / "brightness").write_text("115\n")
        self.sonido = "Volume: 0.75\n"
        # Nunca el wpctl de verdad: tampoco para leer.
        leer = mock.patch.object(rh, "leer_volumen", lambda: self.sonido, create=True)
        leer.start()
        self.addCleanup(leer.stop)
        # Nunca la lista real de ventanas.
        self.ventanas, self.no_cierran = [], set()
        for nombre, valor in (("leer_ventanas", lambda: list(self.ventanas)), ("ESPERA_CIERRE", 0)):
            cambio = mock.patch.object(rh, nombre, valor, create=True)
            cambio.start()
            self.addCleanup(cambio.stop)
        # Cada cliente es un proceso nuevo: acá corren todos en el mismo y hay que simularlo.
        momento = mock.patch.object(rh, "momento_de_arranque", itertools.count(1000.0).__next__)
        momento.start()
        self.addCleanup(momento.stop)
        brillo = mock.patch.object(rh, "CARPETA_BRILLO", self.raiz / "backlight", create=True)
        brillo.start()
        self.addCleanup(brillo.stop)

        entorno = mock.patch.dict(os.environ, {"RH_ASISTENTE_SOCKET": str(self.rutas.socket)})
        entorno.start()
        self.addCleanup(entorno.stop)

    def app(self, ident, nombre, extra="", exec_="programa"):
        (self.apps / f"{ident}.desktop").write_text(
            f"[Desktop Entry]\nType=Application\nName={nombre}\nExec={exec_}\n{extra}\n")

    def ejecutar(self, argv):
        self.corridos.append(argv)
        if argv[:2] == ["hyprctl", "dispatch"]:
            self.ventanas = [v for v in self.ventanas
                             if v["address"] not in argv[2] or v["address"] in self.no_cierran]
        if argv[0] in self.fallar:
            raise rh.Fallo(self.fallar[argv[0]])

    def esperar(self, evento, segundos):
        """Reloj falso: anota la espera y no demora."""
        self.esperas.append(segundos)
        return evento.is_set()

    def arrancar(self):
        self.servicio = rh.Servicio(
            self.rutas, self.gemini, self.ejecutar, esperar=self.esperar,
            carpetas_apps=[self.apps], casa=self.casa, grabador=self.grabador,
            avisador=lambda titulo, cuerpo: self.avisos.append((titulo, cuerpo)),
            esperar_grabacion=lambda evento, segundos: self.esperar_grabacion(evento, segundos))
        servidor = rh.crear_servidor(self.servicio)
        hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01})
        hilo.start()

        def parar():
            servidor.shutdown()
            hilo.join()
            servidor.server_close()
        self.addCleanup(parar)

    def cliente(self, *argumentos):
        salida, errores = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
            codigo = rh.main(list(argumentos))
        return codigo, salida.getvalue(), errores.getvalue()

    def pedir(self, *partes, texto="una orden", simular=False):
        self.gemini.partes = list(partes)
        if not hasattr(self, "servicio"):
            self.arrancar()
        return self.cliente("pedir", *(["--simular"] if simular else []), texto)

    def historial(self):
        return [json.loads(l) for l in (self.rutas.estado / "historial.jsonl").read_text().splitlines()]


class Ordenes(Base):
    def test_accion_permitida_se_ejecuta(self):
        codigo, salida, errores = self.pedir(llamada("brillo", direccion="bajar"))
        self.assertEqual((codigo, errores), (0, ""))
        self.assertEqual(salida, "Brillo al 45 %  [brillo (direccion: bajar): hecho]\n")
        self.assertEqual(self.corridos, [["brightnessctl", "--quiet", "--min-value=13", "set", "10%-"]])

    def test_minimo_de_brillo_segun_la_pantalla(self):
        for maximo, minimo in (("65535", 3277), ("7", 1)):
            self.corridos.clear()
            (self.raiz / "backlight/panel/max_brightness").write_text(maximo)
            self.assertEqual(self.pedir(llamada("brillo", direccion="bajar"))[0], 0)
            self.assertIn(f"--min-value={minimo}", self.corridos[0])

    def ajustar(self, accion, **argumentos):
        """Pide el nivel y devuelve la frase, sin la parte técnica."""
        self.corridos.clear()
        codigo, salida, _ = self.pedir(llamada(accion, **argumentos))
        return codigo, salida.split("  [")[0]

    def test_brillo_exacto(self):
        actual = self.raiz / "backlight/panel/brightness"
        for argumentos, crudo, frase in (
                ({"porcentaje": 60}, 153, "Brillo al 60 %"),
                ({"direccion": "bajar", "porcentaje": 45}, 115, "Brillo al 45 %"),
                ({"porcentaje": 100}, 255, "Brillo al 100 %, el máximo"),
                ({"porcentaje": 2}, 13, "Brillo al 5 %, el mínimo permitido (pediste 2 %)"),
                ({"porcentaje": 0}, 13, "Brillo al 5 %, el mínimo permitido (pediste 0 %)"),
                ({"porcentaje": 5}, 13, "Brillo al 5 %, el mínimo permitido"),
                ({"porcentaje": 60}, 51, "Brillo al 20 % (pediste 60 %)")):  # la pantalla no obedeció
            actual.write_text(str(crudo))
            self.assertEqual(self.ajustar("brillo", **argumentos), (0, frase))
            self.assertEqual(self.corridos, [
                ["brightnessctl", "--quiet", "--min-value=13", "set", f"{argumentos['porcentaje']}%"]])

    def test_volumen_exacto(self):
        for argumentos, sonido, frase in (
                ({"porcentaje": 30}, "Volume: 0.30\n", "Volumen al 30 %"),
                ({"direccion": "subir", "porcentaje": 100}, "Volume: 1.00\n", "Volumen al 100 %, el máximo"),
                ({"porcentaje": 0}, "Volume: 0.00\n", "Volumen al 0 %"),
                ({"porcentaje": 40}, "Volume: 0.40 [MUTED]\n", "Volumen al 40 %, silenciado")):
            self.sonido = sonido
            self.assertEqual(self.ajustar("volumen", **argumentos), (0, frase))
            self.assertEqual(self.corridos, [["wpctl", "set-volume", "--limit", "1.0", "@DEFAULT_AUDIO_SINK@",
                                              f"{argumentos['porcentaje']}%"]])

    def test_sin_porcentaje_sigue_de_a_pasos_y_dice_donde_quedo(self):
        self.assertEqual(self.ajustar("brillo", direccion="subir"), (0, "Brillo al 45 %"))
        self.assertEqual(self.corridos, [["brightnessctl", "--quiet", "set", "+10%"]])
        self.sonido = "Volume: 0.80 [MUTED]\n"
        self.assertEqual(self.ajustar("volumen", direccion="silenciar"), (0, "Volumen al 80 %, silenciado"))

    def test_porcentaje_fuera_de_rango_no_corre(self):
        for accion in ("brillo", "volumen"):
            for porcentaje in (-1, 101, 150, True, "60", 45.5):
                codigo, frase = self.ajustar(accion, porcentaje=porcentaje)
                self.assertEqual((codigo, frase), (1, (
                    f"{accion.capitalize()}: no lo hice, porcentaje tiene que ser un número entre 0 y 100")))
                self.assertEqual(self.corridos, [])

    def test_direccion_y_porcentaje_que_se_contradicen_no_corren(self):
        # Brillo al 45 % y volumen al 75 %.
        for accion, direccion, porcentaje, motivo in (
                ("volumen", "silenciar", 30, "silenciar no lleva un porcentaje"),
                ("volumen", "subir", 10, "está al 75 % y subir al 10 % lo bajaría"),
                ("volumen", "bajar", 80, "está al 75 % y bajar al 80 % lo subiría"),
                ("brillo", "subir", 10, "está al 45 % y subir al 10 % lo bajaría"),
                ("brillo", "bajar", 60, "está al 45 % y bajar al 60 % lo subiría")):
            self.assertEqual(self.ajustar(accion, direccion=direccion, porcentaje=porcentaje),
                             (1, f"{accion.capitalize()}: no lo hice, {motivo}"))
            self.assertEqual(self.corridos, [])
        for accion, direccion, porcentaje in (("volumen", "subir", 80), ("volumen", "bajar", 30),
                                              ("brillo", "subir", 60), ("brillo", "bajar", 10)):
            self.assertEqual(self.ajustar(accion, direccion=direccion, porcentaje=porcentaje)[0], 0)
            self.assertEqual(self.corridos[0][-1], f"{porcentaje}%")

    def test_bajar_por_debajo_del_minimo_no_sube(self):
        (self.raiz / "backlight/panel/brightness").write_text("8")  # 3 %: el piso es 5 %
        self.assertEqual(self.ajustar("brillo", direccion="bajar", porcentaje=2)[0], 1)
        self.assertEqual(self.corridos, [])

    def test_porcentaje_vacio_no_se_ignora(self):
        for vacio in ("", None):
            self.assertEqual(self.ajustar("brillo", direccion="bajar", porcentaje=vacio)[0], 1)
            self.assertEqual(self.corridos, [])
            self.assertEqual(self.ajustar("brillo", direccion=vacio, porcentaje=60)[0], 0)

    def test_pantalla_que_desaparece_entre_lecturas(self):
        leer = rh._leer_pantalla
        with mock.patch.object(rh, "_leer_pantalla", lambda *a: leer(*a) if len(a) == 2 else None):
            codigo, frase = self.ajustar("brillo", direccion="bajar", porcentaje=10)
        self.assertEqual((codigo, self.corridos), (1, []))
        self.assertEqual(frase, "Brillo: no lo hice, no encontré una pantalla con brillo regulable")

    def test_lo_ejecutado_se_anota_aunque_falle_la_frase(self):
        with mock.patch.dict(rh.LECTURAS, brillo_actual=mock.Mock(side_effect=ValueError)):
            codigo, salida, _ = self.pedir(llamada("brillo", porcentaje=60), llamada("volumen", direccion="subir"))
        self.assertEqual((codigo, len(self.corridos)), (0, 2))
        self.assertIn("Brillo: lo pedí, pero no pude comprobar cómo quedó", salida)
        self.assertEqual([l["accion"] for l in self.historial()[0]["llamadas"]], ["brillo", "volumen"])

    def test_sin_nivel_actual_no_se_arriesga(self):
        self.sonido = ""
        self.assertEqual(self.ajustar("volumen", direccion="subir", porcentaje=80),
                         (1, "Volumen: no lo hice, no se pudo leer el volumen"))
        self.assertEqual(self.corridos, [])

    def test_el_detalle_tecnico_va_aparte_al_simular_y_al_fallar(self):
        self.arrancar()
        cola = self.servicio.suscribir()
        self.fallar["wpctl"] = "código 1"
        for pedido, simular, texto, detalle in (
                (llamada("brillo", porcentaje=45), False, "Brillo al 45 %", None),
                (llamada("suspender"), True, "Suspender: simulado, no hice nada",
                 "suspender: simulado, correría: systemctl suspend"),
                (llamada("volumen", direccion="subir"), False, "Volumen: falló, código 1",
                 "volumen (direccion: subir): falló, código 1"),
                (llamada("nada", a="b"), False, "Nada: no lo hice, esa acción no está en la lista",
                 "nada (a: b): rechazado, esa acción no está en la lista")):
            self.pedir(pedido, simular=simular)
            eventos = [json.loads(cola.get()) for _ in range(cola.qsize())]
            self.assertEqual((eventos[-2]["texto"], eventos[-2].get("detalle")), (texto, detalle))

    def test_sin_direccion_ni_porcentaje_se_rechaza(self):
        self.assertEqual(self.ajustar("brillo"), (1, "Brillo: no lo hice, falta direccion o porcentaje"))
        self.assertEqual(self.corridos, [])

    def test_si_no_se_puede_comprobar_el_nivel_lo_dice(self):
        (self.raiz / "backlight/panel/brightness").unlink()
        self.assertEqual(self.ajustar("brillo", porcentaje=60),
                         (0, "Brillo: lo pedí, pero no pude comprobar cómo quedó"))
        self.sonido = "cualquier cosa"
        self.assertEqual(self.ajustar("volumen", porcentaje=60),
                         (0, "Volumen: lo pedí, pero no pude comprobar cómo quedó"))

    def test_frases_para_personas(self):
        (self.casa / "Documentos").mkdir()
        (self.casa / "Documentos/factura mayo.pdf").touch()
        for pedido, frase in (
                (llamada("abrir_app", nombre="firefox"), "Abrí Firefox"),
                (llamada("abrir_web", url="https://www.youtube.com/"), "Abrí youtube.com"),
                (llamada("abrir_web", url="https://www.youtube.com", navegador="firefox"),
                 "Abrí youtube.com en Firefox"),
                (llamada("abrir_archivo", nombre="factura"), "Abrí ~/Documentos/factura mayo.pdf"),
                (llamada("suspender"), "Suspendí la PC"),
                (llamada("abrir_app", nombre="nada"), "Abrir app: no lo hice, no encontré la app «nada»"),
                (llamada("borrar_todo"), "Borrar todo: no lo hice, esa acción no está en la lista")):
            _, salida, _ = self.pedir(pedido)
            self.assertEqual(salida.splitlines()[-1].split("  [")[0], frase)

    def test_frase_al_simular_y_al_fallar(self):
        _, salida, _ = self.pedir(llamada("brillo", porcentaje=45), simular=True)
        self.assertEqual(salida, "Brillo (porcentaje: 45): simulado, no hice nada  [brillo (porcentaje: 45): "
                                 "simulado, correría: brightnessctl --quiet --min-value=13 set 45%]\n")
        self.fallar["brightnessctl"] = "brightnessctl terminó con código 1"
        self.assertEqual(self.ajustar("brillo", porcentaje=45),
                         (1, "Brillo: falló, brightnessctl terminó con código 1"))

    def test_los_eventos_llevan_solo_la_frase(self):
        self.arrancar()
        cola = self.servicio.suscribir()
        self.pedir(llamada("suspender"))
        eventos = []
        while not cola.empty():
            eventos.append(json.loads(cola.get()))
        self.assertEqual([e["texto"] for e in eventos if e["estado"] == "confirmando"], [
            *(f"Suspendo en {n} segundos" for n in (5, 4, 3, 2)), "Suspendo en 1 segundo"])
        self.assertEqual(eventos[-2]["texto"], "Suspendí la PC")

    def test_sin_pantalla_regulable_no_baja_el_brillo(self):
        (self.raiz / "backlight/panel/max_brightness").unlink()
        codigo, salida, _ = self.pedir(llamada("brillo", direccion="bajar"))
        self.assertEqual(codigo, 1)
        self.assertIn("no encontré una pantalla", salida)
        self.assertEqual(self.corridos, [])

    def test_acciones_de_volumen(self):
        for direccion, final in (("subir", "5%+"), ("bajar", "5%-"), ("silenciar", "toggle")):
            self.corridos.clear()
            self.assertEqual(self.pedir(llamada("volumen", direccion=direccion))[0], 0)
            self.assertEqual([c[0] for c in self.corridos], ["wpctl"])
            self.assertEqual(self.corridos[0][-1], final)

    def test_accion_desconocida_se_rechaza(self):
        codigo, salida, _ = self.pedir(llamada("borrar_todo", ruta="/"))
        self.assertEqual(codigo, 1)
        self.assertIn("borrar_todo (ruta: /): rechazado, esa acción no está en la lista", salida)
        self.assertEqual(self.corridos, [])

    def test_argumento_malo_se_rechaza(self):
        for argumentos in ({"direccion": "10%; reboot"}, {}, {"direccion": 5}, {"direccion": ["bajar"]},
                           {"direccion": "bajar", "extra": "x"}):
            codigo, salida, _ = self.pedir(llamada("brillo", **argumentos))
            self.assertEqual(codigo, 1, argumentos)
            self.assertIn("rechazado", salida)
        self.assertEqual(self.corridos, [])

    def test_sin_llamadas_no_entendi(self):
        codigo, salida, _ = self.pedir({"text": "¡Hola!"}, texto="hola")
        self.assertEqual((codigo, salida), (1, "No entendí qué hacer. No hice nada.\n"))
        self.assertEqual(self.corridos, [])

    def test_varias_llamadas_en_orden(self):
        codigo, salida, _ = self.pedir(
            llamada("abrir_app", nombre="Firefox"), llamada("abrir_web", url="https://www.youtube.com"))
        self.assertEqual(codigo, 0)
        self.assertEqual(self.corridos, [
            ["gio", "launch", str(self.apps / "firefox.desktop")],
            ["gio", "open", "https://www.youtube.com"]])
        self.assertEqual(len(salida.splitlines()), 2)

    def test_un_rechazo_no_frena_al_resto_pero_sale_con_error(self):
        codigo, _, _ = self.pedir(llamada("nada"), llamada("volumen", direccion="subir"))
        self.assertEqual(codigo, 1)
        self.assertEqual(len(self.corridos), 1)

    def test_demasiadas_llamadas_no_corren(self):
        codigo, salida, _ = self.pedir(*[llamada("brillo", direccion="bajar")] * 6)
        self.assertEqual(codigo, 1)
        self.assertIn("demasiadas acciones", salida)
        self.assertEqual(self.corridos, [])

    def test_comando_que_falla_se_informa(self):
        self.fallar["wpctl"] = "terminó con error 1"
        codigo, salida, _ = self.pedir(llamada("volumen", direccion="subir"))
        self.assertEqual((codigo, salida), (1, (
            "Volumen: falló, terminó con error 1  [volumen (direccion: subir): falló, terminó con error 1]\n")))

    def test_suspender_rechazado_por_el_sistema_no_figura_como_hecho(self):
        self.fallar["systemctl"] = "systemctl terminó con código 1: Operation inhibited"
        codigo, salida, _ = self.pedir(llamada("suspender"))
        self.assertEqual(codigo, 1)
        self.assertIn("suspender: falló, systemctl terminó con código 1: Operation inhibited", salida)
        self.assertNotIn("hecho", salida)
        self.assertEqual(self.historial()[0]["llamadas"][0]["estado"], "fallo")

    def test_simular_no_ejecuta(self):
        codigo, salida, _ = self.pedir(
            llamada("brillo", direccion="subir"), llamada("suspender"), simular=True)
        self.assertEqual(codigo, 0)
        self.assertIn("simulado, correría: brightnessctl --quiet set +10%", salida)
        self.assertIn("simulado, correría: systemctl suspend", salida)
        self.assertEqual((self.corridos, self.esperas), ([], []))
        self.assertTrue(self.historial()[0]["simular"])

    def test_simular_mal_formado_no_se_toma_como_real(self):
        self.gemini.partes = [llamada("brillo", direccion="bajar")]
        self.arrancar()
        for pedido in ({"simular": "si"}, {"simulado": True}):
            respuesta = list(rh.hablar(self.rutas.socket, {"orden": "pedir", "texto": "x", **pedido}))
            self.assertFalse(respuesta[-1]["ok"])
        self.assertEqual((self.corridos, self.gemini.pedidos), ([], []))

    def test_gemini_sabe_como_se_llama(self):
        self.pedir(texto="Pixel, subí el volumen")
        for instruccion in (self.gemini.pedidos[0][0]["systemInstruction"]["parts"][0]["text"],
                            rh.INSTRUCCIONES_AUDIO):
            self.assertIn("Te llamás Pixel", instruccion)

    def test_pedido_a_gemini(self):
        self.pedir(texto="bajá el brillo")
        cuerpo, clave = self.gemini.pedidos[0]
        self.assertEqual(clave, CLAVE)
        self.assertEqual(cuerpo["contents"][0]["parts"], [{"text": "bajá el brillo"}])
        funciones = {f["name"]: f for f in cuerpo["tools"][0]["functionDeclarations"]}
        self.assertEqual(set(funciones), {
            "brillo", "volumen", "abrir_app", "abrir_web", "abrir_archivo", "cerrar_app", "suspender"})
        parametros = funciones["brillo"]["parameters"]
        self.assertEqual(parametros["properties"]["direccion"]["enum"], ["subir", "bajar"])
        self.assertEqual(parametros["properties"]["porcentaje"]["type"], "INTEGER")
        self.assertNotIn("required", parametros)
        self.assertEqual(funciones["abrir_web"]["parameters"]["required"], ["url"])
        self.assertNotIn("parameters", funciones["suspender"])


class Abrir(Base):
    def test_app_desconocida_no_corre_nada(self):
        codigo, salida, _ = self.pedir(llamada("abrir_app", nombre="Fotochop"))
        self.assertEqual(codigo, 1)
        self.assertIn("rechazado, no encontré la app «Fotochop»", salida)
        self.assertEqual(self.corridos, [])

    def test_app_por_nombre_en_espanol_y_por_parte_del_nombre(self):
        self.app("com.microsoft.VSCode", "Visual Studio Code")
        for nombre, archivo in (("CALCULADORA", "org.gnome.Calculator"), ("studio code", "com.microsoft.VSCode")):
            self.corridos.clear()
            self.pedir(llamada("abrir_app", nombre=nombre))
            self.assertEqual(self.corridos, [["gio", "launch", str(self.apps / f"{archivo}.desktop")]])

    def test_varias_apps_parecidas_se_devuelven(self):
        self.app("lo-writer", "LibreOffice Writer")
        self.app("lo-calc", "LibreOffice Calc")
        codigo, salida, _ = self.pedir(llamada("abrir_app", nombre="libreoffice"))
        self.assertEqual(codigo, 1)
        self.assertIn("LibreOffice Calc", salida)
        self.assertIn("LibreOffice Writer", salida)
        self.assertEqual(self.corridos, [])

    def test_app_oculta_o_con_sudo_no_se_abre(self):
        self.app("oculta", "Oculta", "NoDisplay=true")
        self.app("raiz", "Raiz", exec_="pkexec /usr/bin/raiz")
        for nombre in ("Oculta", "Raiz"):
            self.assertEqual(self.pedir(llamada("abrir_app", nombre=nombre))[0], 1)
        self.assertEqual(self.corridos, [])

    def test_exec_con_sudo_disimulado_no_se_abre(self):
        self.app("a", "Zeta", exec_=r"env\ssudo\sx")
        self.app("b", "Yota", "Exec=sudo x")
        self.app("c", "Xi", exec_="sudo-rs x")
        self.app("d", "Rho", exec_="s'u'do x")
        self.app("e", "Tau", exec_="su%udo x")
        self.app("f", "Fi", " Exec=sudo x")
        self.app("g", "Psi", exec_="sudo x\x0cExec=programa")
        for nombre in ("Zeta", "Yota", "Xi", "Rho", "Tau", "Fi", "Psi"):
            codigo, salida, _ = self.pedir(llamada("abrir_app", nombre=nombre))
            self.assertEqual(codigo, 1, nombre)
            self.assertIn("pide permisos de administrador", salida)
        self.assertEqual(self.corridos, [])

    def test_web_solo_http(self):
        for url in ("file:///etc/passwd", "javascript:alert(1)", "ftp://x.com", "youtube.com", "--help",
                    "https://", "https://x.com/a b", "http://[mal"):
            codigo, salida, _ = self.pedir(llamada("abrir_web", url=url))
            self.assertEqual(codigo, 1, url)
            self.assertIn("rechazado", salida)
        self.assertEqual(self.corridos, [])

    def test_web_con_navegador(self):
        url = "https://www.youtube.com"
        self.assertEqual(self.pedir(llamada("abrir_web", url=url, navegador="firefox"))[0], 0)
        self.assertEqual(self.corridos, [["gio", "launch", str(self.apps / "firefox.desktop"), url]])
        # Una app que no es navegador no sirve para abrir una web.
        self.assertEqual(self.pedir(llamada("abrir_web", url=url, navegador="Calculadora"))[0], 1)
        self.assertEqual(len(self.corridos), 1)

    def test_archivo_unico_se_abre(self):
        (self.casa / "Documentos").mkdir()
        archivo = self.casa / "Documentos" / "Factura Año.pdf"
        archivo.touch()
        for carpeta in (".oculta", "node_modules"):
            (self.casa / carpeta).mkdir()
            (self.casa / carpeta / "factura.pdf").touch()
        self.assertEqual(self.pedir(llamada("abrir_archivo", nombre="factura ano"))[0], 0)
        self.assertEqual(self.corridos, [["gio", "open", str(archivo)]])

    def test_varios_archivos_se_devuelven_para_elegir(self):
        for nombre in ("factura-enero.pdf", "factura-marzo.pdf"):
            (self.casa / nombre).touch()
        codigo, salida, _ = self.pedir(llamada("abrir_archivo", nombre="factura"))
        self.assertEqual(codigo, 1)
        self.assertEqual(len(salida.splitlines()), 1)
        self.assertIn("factura-enero.pdf", salida)
        self.assertIn("factura-marzo.pdf", salida)
        self.assertEqual(self.corridos, [])
        # Con el nombre completo ya no hay duda.
        self.assertEqual(self.pedir(llamada("abrir_archivo", nombre="factura-marzo.pdf"))[0], 0)
        self.assertEqual(self.corridos, [["gio", "open", str(self.casa / "factura-marzo.pdf")]])

    def test_archivo_inexistente(self):
        codigo, salida, _ = self.pedir(llamada("abrir_archivo", nombre="../../etc/passwd"))
        self.assertEqual(codigo, 1)
        self.assertIn("no encontré ningún archivo", salida)
        self.assertEqual(self.corridos, [])

    def test_enlace_que_sale_de_la_carpeta_personal_no_se_abre(self):
        afuera = self.raiz / "secreto.txt"
        afuera.touch()
        (self.casa / "secreto.txt").symlink_to(afuera)
        codigo, salida, _ = self.pedir(llamada("abrir_archivo", nombre="secreto.txt"))
        self.assertEqual(codigo, 1)
        self.assertIn("no encontré ningún archivo", salida)
        self.assertEqual(self.corridos, [])
        # Un enlace a algo de adentro sí sirve.
        (self.casa / "nota.txt").touch()
        (self.casa / "atajo.txt").symlink_to(self.casa / "nota.txt")
        self.assertEqual(self.pedir(llamada("abrir_archivo", nombre="atajo.txt"))[0], 0)
        self.assertEqual(self.corridos, [["gio", "open", str(self.casa / "atajo.txt")]])

    def test_busqueda_cortada_no_abre_el_unico_resultado(self):
        (self.casa / "docs").mkdir()
        archivo = self.casa / "docs" / "factura.pdf"
        archivo.touch()
        with mock.patch.object(rh, "buscar_archivos", return_value=([str(archivo)], True)):
            codigo, salida, _ = self.pedir(llamada("abrir_archivo", nombre="factura"))
        self.assertEqual(codigo, 1)
        self.assertIn("la búsqueda no terminó", salida)
        self.assertIn("~/docs/factura.pdf", salida)
        self.assertEqual(self.corridos, [])

    def test_ruta_completa_se_abre_sin_buscar(self):
        (self.casa / "docs").mkdir()
        (self.casa / ".oculta").mkdir()
        archivo = self.casa / "docs" / "factura.pdf"
        archivo.touch()
        (self.casa / ".oculta" / "x.pdf").touch()
        (self.raiz / "afuera.pdf").touch()
        with mock.patch.object(rh, "LIMITE_BUSQUEDA", -1, create=True):  # la búsqueda no llega a mirar nada
            self.assertEqual(self.pedir(llamada("abrir_archivo", nombre="~/docs/factura.pdf"))[0], 0)
            self.assertEqual(self.corridos, [["gio", "open", str(archivo)]])
            for nombre in ("~/.oculta/x.pdf", "~/../afuera.pdf", "~/docs"):
                self.assertEqual(self.pedir(llamada("abrir_archivo", nombre=nombre))[0], 1, nombre)
        self.assertEqual(len(self.corridos), 1)

    def test_carpeta_colgada_no_traba_el_servicio(self):
        colgada = self.casa / "red"
        colgada.mkdir()
        (self.casa / "factura.pdf").touch()
        soltar = threading.Event()
        self.addCleanup(soltar.set)
        real = os.scandir

        def scandir(ruta="."):
            if str(ruta) == str(colgada):
                soltar.wait(5)
            return real(ruta)
        inicio = time.monotonic()
        with (mock.patch("os.scandir", scandir),
              mock.patch.object(rh, "LIMITE_BUSQUEDA", 0.1, create=True)):
            for nombre, mensaje in (("factura", "la búsqueda no terminó"), ("nada", "en el tiempo de búsqueda")):
                codigo, salida, _ = self.pedir(llamada("abrir_archivo", nombre=nombre))
                self.assertEqual(codigo, 1)
                self.assertIn(mensaje, salida)
            self.assertEqual(self.corridos, [])
            self.assertEqual(self.pedir(llamada("volumen", direccion="subir"))[0], 0)
        self.assertLess(time.monotonic() - inicio, 4)

    def test_no_entra_en_otros_discos(self):
        otro = self.casa / "disco"
        otro.mkdir()
        (otro / "factura.pdf").touch()
        real = os.stat

        def stat(ruta, *a, **k):
            if str(ruta) == str(otro):
                return mock.Mock(st_dev=-1)
            return real(ruta, *a, **k)
        with mock.patch("os.stat", stat):
            self.assertEqual(rh.buscar_archivos("factura", self.casa), ([], False))
        self.assertEqual(len(rh.buscar_archivos("factura", self.casa)[0]), 1)

    def test_nombres_comunes_no_se_confunden_con_programas(self):
        archivo = self.casa / "su factura.pdf"
        archivo.touch()
        url = "https://wiki.archlinux.org/title/sudo"
        self.assertEqual(self.pedir(llamada("abrir_archivo", nombre="su factura"), llamada("abrir_web", url=url))[0], 0)
        self.assertEqual(self.corridos, [["gio", "open", str(archivo)], ["gio", "open", url]])

    def test_busqueda_con_limites(self):
        for n in range(40):
            (self.casa / f"nota{n}.txt").touch()
        encontrados, cortada = rh.buscar_archivos("nota", self.casa, maximo=5)
        self.assertEqual((len(encontrados), cortada), (5, True))
        self.assertEqual(rh.buscar_archivos("nota", self.casa, segundos=-1), ([], True))


class Cerrar(Base):
    def setUp(self):
        super().setUp()
        self.app("brave-browser", "Brave", "StartupWMClass=brave-browser")
        self.ventana("0x1a", "firefox", "YouTube — Mozilla Firefox", "1")
        self.ventana("0x2b", "brave-browser", "Ofertas de Firefox", "5")
        self.ventana("0x3c", "org.gnome.Calculator", "Calculadora", "2")

    def ventana(self, direccion, clase, titulo="", espacio="1", **mas):
        self.ventanas.append({"address": direccion, "class": clase, "initialClass": clase, "title": titulo,
                              "mapped": True, "pid": 7, "workspace": {"name": espacio}, **mas})

    def cerrar(self, nombre, **opciones):
        self.corridos.clear()
        codigo, salida, _ = self.pedir(llamada("cerrar_app", nombre=nombre), **opciones)
        return codigo, salida.split("  [")[0].strip()

    @staticmethod
    def orden(direccion):
        return ["hyprctl", "dispatch", f'hl.dsp.window.close({{ window = "address:{direccion}" }})']

    def test_cierra_todas_las_ventanas_en_todos_los_espacios(self):
        self.ventana("0x4d", "firefox", "Otra", "3")
        self.ventana("0x5e", "firefox", "Escondida", "special:S-console", hidden=True)
        self.assertEqual(self.cerrar("Firefox"), (0, "Cerré Firefox: 3 ventanas"))
        self.assertEqual(self.corridos, [self.orden(d) for d in ("0x1a", "0x4d", "0x5e")])
        self.assertEqual([v["address"] for v in self.ventanas], ["0x2b", "0x3c"])

    def test_como_se_la_puede_nombrar(self):
        self.ventana("0x9", "raro.editor", "Diseño final")
        self.ventana("0xa", "nueva", "x", initialClass="vieja")
        for nombre, frase in (("CALCULADORÁ", "Cerré Calculator: 1 ventana"),   # nombre en español
                              ("gnome calculator", "Cerré Calculator: 1 ventana"),
                              ("brave", "Cerré Brave: 1 ventana"),
                              ("editor", "Cerré raro.editor: 1 ventana"),
                              ("diseno", "Cerré 1 ventana de raro.editor: «Diseño final»"),
                              ("vieja", "Cerré nueva: 1 ventana")):
            antes = list(self.ventanas)
            self.assertEqual(self.cerrar(nombre), (0, frase), nombre)
            self.assertEqual(len(self.corridos), 1)
            self.ventanas = antes

    def test_por_el_titulo_cierra_solo_esas_ventanas(self):
        self.ventana("0x4d", "firefox", "Correo — Mozilla Firefox")
        self.assertEqual(self.cerrar("youtube"), (0, "Cerré 1 ventana de Firefox: «YouTube — Mozilla Firefox»"))
        self.assertEqual(self.corridos, [self.orden("0x1a")])
        self.assertEqual([v["address"] for v in self.ventanas], ["0x2b", "0x3c", "0x4d"])
        # Por el nombre de la app siguen siendo todas.
        self.ventana("0x5e", "firefox", "YouTube")
        self.assertEqual(self.cerrar("firefox"), (0, "Cerré Firefox: 2 ventanas"))

    def test_una_app_instalada_sin_ventanas_no_cierra_otra_por_el_titulo(self):
        self.app("firefox-beta", "Navegador Beta")
        self.app("navegador-dos", "Navegador Dos")
        self.app("raiz", "Editor Raíz", exec_="pkexec editor")
        self.ventanas = self.ventanas[1:]  # Firefox cerrado; Brave dice "Ofertas de Firefox"
        self.ventana("0x7", "kitty", "Navegador y editor raíz")
        for nombre, app in (("Firefox", "Firefox"), ("firef", "Firefox"), ("editor raíz", "Editor Raíz"),
                            ("navegador", "navegador")):  # varias instaladas
            self.assertEqual(self.cerrar(nombre), (
                1, f"Cerrar app: no lo hice, no hay ninguna ventana de {app} abierta"))
            self.assertEqual(self.corridos, [])
        self.ventana("0x8", "firefox-nightly-raro")  # tampoco otra que empieza igual
        self.assertEqual(self.cerrar("Firefox")[0], 1)
        self.assertEqual(self.corridos, [])
        self.assertEqual(self.cerrar("Ofertas"), (0, "Cerré 1 ventana de Brave: «Ofertas de Firefox»"))
        self.assertEqual(self.corridos, [self.orden("0x2b")])

    def test_varias_por_el_titulo(self):
        for i in range(4):
            self.ventana(f"0x7{i}", "firefox", f"Mapa {i} " + "x" * 80)
        self.ventana("0x9", "firefox", "Otra")
        titulos = ", ".join(f"«Mapa {i} {'x' * 33}…»" for i in range(3))
        self.assertEqual(self.cerrar("mapa", simular=True)[0], 0)
        self.no_cierran = {"0x70"}
        self.assertEqual(self.cerrar("mapa"), (0, (
            "Cerré 3 de 4 ventanas de Firefox con ese título; una sigue abierta, puede estar esperando que guardes")))
        self.assertEqual(self.cerrar("mapa"), (1, (
            f"Cerrar app: falló, la ventana «Mapa 0 {'x' * 33}…» de Firefox sigue abierta, "
            "puede estar esperando que guardes")))
        for i in range(1, 4):
            self.ventana(f"0x7{i}", "firefox", f"Mapa {i} " + "x" * 80)
        self.no_cierran = set()
        self.assertEqual(self.cerrar("mapa"), (0, f"Cerré 4 ventanas de Firefox: {titulos} y 1 más"))
        self.assertIn("0x9", [v["address"] for v in self.ventanas])

    def test_el_maximo_cuenta_solo_las_que_se_cerrarian(self):
        for i in range(12):
            self.ventana(f"0xf{i}", "firefox", "Otra")
        self.assertEqual(self.cerrar("firefox")[0], 1)
        self.assertEqual(self.cerrar("youtube")[0], 0)
        self.assertEqual(len(self.corridos), 1)

    def test_si_hyprctl_falla_a_mitad_dice_cuantas_cerro(self):
        self.ventana("0x4d", "firefox")
        self.ventana("0x5e", "firefox")
        correr, ver = self.ejecutar, {"lista": True}

        def fallar(argv):
            if len(self.corridos) == 2:
                raise rh.Fallo("hyprctl terminó con código 1")
            correr(argv)

        def leer():
            if self.corridos and not ver["lista"]:
                raise rh.Fallo("x")
            return list(self.ventanas)
        inicial = list(self.ventanas)
        with mock.patch.object(self, "ejecutar", fallar), mock.patch.object(rh, "leer_ventanas", leer):
            for se_ve, no_cierran, frase in (
                    (True, set(), "cerré 2 de 3 ventanas de Firefox y después hyprctl terminó con código 1"),
                    (True, {"0x4d"}, "cerré 1 de 3 ventanas de Firefox y después hyprctl terminó con código 1"),
                    (False, set(), "pedí cerrar 2 de 3 ventanas de Firefox, no pude comprobar cuántas se cerraron, "
                                   "y después hyprctl terminó con código 1")):
                self.ventanas, self.no_cierran, ver["lista"] = list(inicial), no_cierran, se_ve
                self.assertEqual(self.cerrar("firefox"), (1, f"Cerrar app: falló, {frase}"))

    def test_sin_ventanas_no_corre_nada(self):
        self.assertEqual(self.cerrar("Gimp"), (
            1, "Cerrar app: no lo hice, no hay ninguna ventana de Gimp abierta"))
        self.assertEqual(self.corridos, [])

    def test_todo_y_los_nombres_de_una_letra_no_son_una_app(self):
        for clase in ("todoist", "org.x.Todo", "x", "kitty"):
            self.ventana("0x7", clase, "todo.md: todas las ventanas")
        for nombre in ("todo", "Toda", "todos", "todas", "todas las ventanas", "x", "?"):
            self.assertEqual(self.cerrar(nombre), (
                1, f"Cerrar app: no lo hice, «{nombre}» no alcanza para saber qué app cerrar"))
            self.assertEqual(self.corridos, [])
        self.assertEqual(self.cerrar("todoist"), (0, "Cerré todoist: 1 ventana"))

    def test_el_dominio_de_la_clase_solo_no_alcanza(self):
        self.ventana("0x7", "io.github.editor", "example.com")
        for nombre in ("org", "com", "io", "or"):
            self.assertEqual(self.cerrar(nombre), (
                1, f"Cerrar app: no lo hice, no hay ninguna ventana de {nombre} abierta"))
            self.assertEqual(self.corridos, [])
        self.assertEqual(self.cerrar("github editor")[0], 0)
        self.assertEqual(self.cerrar("org.gnome.Calculator")[0], 0)

    def test_la_clase_no_altera_la_terminal(self):
        self.ventana("0x7", "evil\x1b[31mapp\nX")
        self.ventana("0x8", "evil\x1b[31mapp\nY")
        varias = self.cerrar("evil")[1]
        self.ventanas.pop()
        frase = self.cerrar("evil")[1]
        for texto in (varias, frase):
            self.assertTrue(texto.isprintable(), repr(texto))
        self.assertIn("Cerré evil", frase)

    def test_cierre_en_cascada_sigue_con_las_demas(self):
        self.ventana("0x4d", "firefox")
        self.ventana("0x5e", "firefox")

        def cascada(argv):
            self.corridos.append(argv)
            if "0x4d" in argv[2]:
                raise rh.Fallo("hyprctl terminó con código 1")
            se_van = ("0x1a", "0x4d") if "0x1a" in argv[2] else ("0x5e",)
            self.ventanas = [v for v in self.ventanas if v["address"] not in se_van]
        with mock.patch.object(self, "ejecutar", cascada):
            self.assertEqual(self.cerrar("firefox"), (0, "Cerré Firefox: 3 ventanas"))
        self.assertEqual(len(self.corridos), 3)

    def test_en_cascada_y_despues_falla_cuenta_todas_las_que_se_fueron(self):
        self.ventana("0x4d", "firefox")
        self.ventana("0x5e", "firefox")

        def cascada(argv):
            if self.corridos:
                raise rh.Fallo("hyprctl terminó con código 1")
            self.corridos.append(argv)
            self.ventanas = [v for v in self.ventanas if v["address"] not in ("0x1a", "0x4d")]
        with mock.patch.object(self, "ejecutar", cascada):
            self.assertEqual(self.cerrar("firefox"), (1, (
                "Cerrar app: falló, cerré 2 de 3 ventanas de Firefox y después hyprctl terminó con código 1")))

    def test_si_hyprctl_se_cuelga_no_insiste(self):
        for i in range(11):
            self.ventana(f"0xf{i}", "firefox")

        def colgado(argv):
            self.corridos.append(argv)
            return "sigue en marcha"
        with mock.patch.object(self, "ejecutar", colgado):
            self.assertEqual(self.cerrar("firefox"), (1, "Cerrar app: falló, hyprctl no responde"))
        self.assertEqual(len(self.corridos), 1)

    def test_hay_un_limite_para_todo_el_cierre(self):
        for i in range(11):
            self.ventana(f"0xf{i:02}", "firefox")
        correr = self.ejecutar

        def lento(argv):
            time.sleep(0.05)
            correr(argv)
        with (mock.patch.object(self, "ejecutar", lento), mock.patch.object(rh, "ESPERA_COMANDO", 0, create=True),
              mock.patch.object(rh, "LIMITE_CIERRE", 0.12, create=True)):
            codigo, frase = self.cerrar("firefox")
        self.assertEqual(codigo, 1)
        self.assertRegex(frase, r"cerré [1-3] de 12 ventanas de Firefox y después Hyprland tarda demasiado")
        self.assertLess(len(self.corridos), 5)

    def test_varias_apps_no_cierra_ninguna(self):
        self.ventana("0x7", "raro.uno", "Informe")
        self.ventana("0x8", "raro.dos", "Informe")
        for nombre in ("raro", "informe"):
            codigo, frase = self.cerrar(nombre)
            self.assertEqual((codigo, frase), (
                1, "Cerrar app: hay varios, repetí la orden con uno: raro.dos, raro.uno"))
            self.assertEqual(self.corridos, [])

    def test_mas_de_doce_no(self):
        for i in range(11):
            self.ventana(f"0xf{i}", "firefox")
        self.assertEqual(self.cerrar("firefox", simular=True)[0], 0)
        self.ventana("0xff", "firefox")
        self.assertEqual(self.cerrar("firefox"), (
            1, "Cerrar app: no lo hice, Firefox tiene 13 ventanas abiertas y el máximo es 12"))
        self.assertEqual(self.corridos, [])

    def test_direccion_malformada_no_corre_nada(self):
        for mala in ('0x1" }) hl.dsp.exit(', "", None, "0x", "1a", "0x1g", "0x1\n"):
            self.ventanas = self.ventanas[:3]
            self.ventana(mala, "firefox")
            codigo, frase = self.cerrar("firefox")
            self.assertEqual((codigo, self.corridos), (1, []), mala)
            self.assertIn("dirección que no se entiende", frase)

    def test_lista_de_ventanas_ilegible(self):
        for error in (mock.Mock(side_effect=rh.Fallo("no se pudo leer la lista de ventanas")),):
            with mock.patch.object(rh, "leer_ventanas", error):
                self.assertEqual(self.cerrar("firefox"), (
                    1, "Cerrar app: falló, no se pudo leer la lista de ventanas"))
            self.assertEqual(self.corridos, [])

    def test_simular_no_cierra(self):
        self.ventana("0x4d", "firefox")
        codigo, salida, _ = self.pedir(llamada("cerrar_app", nombre="firefox"), simular=True)
        self.assertEqual((codigo, self.corridos, len(self.ventanas)), (0, [], 4))
        self.assertIn("address:0x1a", salida)
        self.assertIn("address:0x4d", salida)

    def test_las_que_siguen_abiertas_se_dicen(self):
        self.ventana("0x4d", "firefox")
        self.ventana("0x5e", "firefox")
        self.no_cierran = {"0x4d"}
        self.assertEqual(self.cerrar("firefox"), (0, (
            "Cerré 2 de 3 ventanas de Firefox; una sigue abierta, puede estar esperando que guardes")))
        self.assertEqual(self.cerrar("firefox"), (1, (
            "Cerrar app: falló, Firefox sigue abierta, puede estar esperando que guardes")))
        self.ventana("0x6f", "firefox")
        self.ventana("0x70", "firefox")
        self.no_cierran = {"0x4d", "0x6f"}
        self.assertEqual(self.cerrar("firefox"), (0, (
            "Cerré 1 de 3 ventanas de Firefox; 2 siguen abiertas, pueden estar esperando que guardes")))

    def test_una_direccion_reusada_por_otra_ventana_no_cuenta_como_abierta(self):
        correr = self.ejecutar

        def reusar(argv):
            correr(argv)
            self.ventana("0x1a", "kitty", pid=99)
        with mock.patch.object(self, "ejecutar", reusar):
            self.assertEqual(self.cerrar("firefox"), (0, "Cerré Firefox: 1 ventana"))

    def test_si_no_se_puede_volver_a_mirar_lo_dice(self):
        leidas = iter([list(self.ventanas)])

        def leer():
            for lista in leidas:
                return lista
            raise rh.Fallo("x")
        with mock.patch.object(rh, "leer_ventanas", leer):
            self.assertEqual(self.cerrar("firefox"), (
                0, "Cerrar app: lo pedí, pero no pude comprobar cómo quedó"))

    def test_varias_apps_en_una_orden(self):
        codigo, salida, _ = self.pedir(llamada("cerrar_app", nombre="Firefox"), llamada("cerrar_app", nombre="Brave"))
        self.assertEqual((codigo, [v["address"] for v in self.ventanas]), (0, ["0x3c"]))


class LeerVentanas(unittest.TestCase):
    def test_lee_hyprctl_y_avisa_si_no_puede(self):
        def correr(salida="", error=None):
            return mock.patch.object(rh.subprocess, "run", side_effect=error, return_value=mock.Mock(stdout=salida))
        with correr('[{"class": "a"}]') as run:
            self.assertEqual(rh.leer_ventanas(), [{"class": "a"}])
            self.assertEqual(run.call_args[0][0], ["hyprctl", "clients", "-j"])
        for datos in ({"salida": ""}, {"salida": "{}"}, {"salida": "[1]"}, {"salida": "[" * 200_000}, {"error": FileNotFoundError()},
                      {"error": subprocess.TimeoutExpired("x", 1)}):
            with correr(**datos), self.assertRaisesRegex(rh.Fallo, "lista de ventanas"):
                rh.leer_ventanas()


class Confirmar(Base):
    def test_suspender_espera_cinco_segundos(self):
        codigo, salida, _ = self.pedir(llamada("suspender"))
        self.assertEqual(codigo, 0)
        self.assertEqual(sum(self.esperas), 5)
        self.assertEqual(self.corridos, [["systemctl", "suspend"]])
        self.assertIn("rh-asistente cancelar", salida)

    def test_suspender_se_puede_cancelar(self):
        en_cuenta, seguir = threading.Event(), threading.Event()

        def esperar(evento, _):
            en_cuenta.set()
            seguir.wait(5)
            return evento.is_set()
        self.esperar = esperar
        self.gemini.partes = [llamada("suspender"), llamada("brillo", direccion="bajar")]
        self.arrancar()
        respuesta = []
        hilo = threading.Thread(target=lambda: respuesta.extend(
            rh.hablar(self.rutas.socket, {"orden": "pedir", "texto": "x", "simular": False})))
        hilo.start()
        self.assertTrue(en_cuenta.wait(5))
        self.assertEqual(self.cliente("cancelar"), (0, "Orden cancelada.\n", ""))
        seguir.set()
        hilo.join(5)
        self.assertEqual([a["estado"] for a in respuesta[-1]["acciones"]], ["cancelado", "cancelado"])
        self.assertEqual(self.corridos, [])

    def test_ctrl_c_en_la_cuenta_cancela_esa_orden(self):
        self.pedir(texto="otra")  # para que el número de orden no sea el primero
        self.servicio._esperar = lambda evento, _: evento.wait(5)
        self.gemini.partes = [llamada("suspender")]
        pedidos, real = [], rh.hablar

        def hablar(ruta, pedido):
            pedidos.append(pedido)
            for respuesta in real(ruta, pedido):
                yield respuesta
                if respuesta["tipo"] == "aviso":
                    raise KeyboardInterrupt
        with mock.patch.object(rh, "hablar", hablar):
            codigo, salida, errores = self.cliente("pedir", "suspendete")
        self.assertEqual((codigo, errores), (130, ""))
        self.assertEqual(pedidos[1:], [{"orden": "cancelar", "id": 2}])
        self.assertTrue(salida.endswith("Orden cancelada.\n"))
        limite = time.monotonic() + 5
        while len(self.historial()) < 2 and time.monotonic() < limite:
            time.sleep(0.005)
        self.assertEqual(self.historial()[1]["llamadas"][0]["estado"], "cancelado")
        self.assertEqual(self.corridos, [])

    def test_cancelar_despues_de_ejecutar_dice_la_verdad(self):
        self.gemini.partes = [llamada("brillo", direccion="bajar")]
        self.arrancar()
        anotando, seguir = threading.Event(), threading.Event()
        self.addCleanup(seguir.set)

        def anotar(_):
            anotando.set()
            seguir.wait(5)
        with mock.patch.object(self.servicio, "_anotar", anotar):
            hilo = threading.Thread(target=lambda: list(
                rh.hablar(self.rutas.socket, {"orden": "pedir", "texto": "x", "simular": False})))
            hilo.start()
            self.assertTrue(anotando.wait(5))
            codigo, salida, errores = self.cliente("cancelar")
            seguir.set()
            hilo.join(5)
        self.assertEqual(len(self.corridos), 1)
        self.assertEqual((codigo, salida), (1, ""))
        self.assertIn("Ya se había ejecutado: no se pudo cancelar", errores)

    def test_cancelar_mientras_piensa(self):
        self.gemini.demora = threading.Event()
        self.gemini.partes = [llamada("brillo", direccion="bajar")]
        self.arrancar()
        hilo = threading.Thread(target=lambda: list(
            rh.hablar(self.rutas.socket, {"orden": "pedir", "texto": "x", "simular": False})))
        hilo.start()
        limite = time.monotonic() + 5
        while not self.gemini.pedidos and time.monotonic() < limite:
            time.sleep(0.005)
        self.assertEqual(self.cliente("cancelar")[0], 0)
        self.gemini.demora.set()
        hilo.join(5)
        self.assertEqual(self.corridos, [])

    def test_cancelar_sin_nada_pendiente(self):
        self.arrancar()
        self.assertEqual(self.cliente("cancelar"), (1, "", "No hay ninguna orden para cancelar.\n"))


class Fallas(Base):
    def comprobar(self, mensaje):
        codigo, salida, errores = self.pedir(llamada("brillo", direccion="bajar"))
        self.assertEqual(codigo, 1)
        self.assertIn(mensaje, errores)
        self.assertEqual((salida, self.corridos), ("", []))

    def test_sin_red(self):
        self.gemini.error = OSError("Name or service not known")
        self.comprobar("No hay conexión con Gemini")

    def test_demora(self):
        self.gemini.error = TimeoutError()
        self.comprobar("Gemini no respondió en 10 s")

    def test_error_de_la_api(self):
        for estado, mensaje in ((400, "error 400"), (403, "rechazó la clave"), (429, "límite de uso"),
                                (503, "no está disponible")):
            self.gemini.estado = estado
            self.comprobar(mensaje)

    def test_respuesta_rara(self):
        for cuerpo in (b"<html>", b"[]", b'{"candidates": 3}',
                       b'{"candidates": [{"content": {"parts": [{"functionCall": {"name": 1}}]}}]}'):
            self.gemini.cuerpo = cuerpo
            self.comprobar("respuesta que no se entiende")

    def test_sin_clave(self):
        self.rutas.clave.unlink()
        self.comprobar("Falta la clave de Gemini")
        self.assertEqual(self.gemini.pedidos, [])

    def test_servicio_apagado(self):
        for orden in (["pedir", "hola"], ["estado"], ["eventos"], ["cancelar"]):
            codigo, salida, errores = self.cliente(*orden)
            self.assertEqual((codigo, salida), (1, ""))
            self.assertIn("El servicio no está en marcha", errores)


class Privacidad(Base):
    def test_la_clave_no_aparece_en_ningun_lado(self):
        self.gemini.cuerpo = json.dumps({"error": {"message": f"clave {CLAVE} inválida"}}).encode()
        self.arrancar()
        eventos = self.servicio.suscribir()
        todo = []
        for estado in (400, 200):
            self.gemini.estado = estado
            todo += self.cliente("pedir", f"mi clave es {CLAVE}")[1:]
        self.gemini.cuerpo = None
        todo += self.pedir(llamada("abrir_app", nombre=CLAVE))[1:]
        self.gemini.error = ValueError(f"Invalid header value {CLAVE}")
        todo += self.pedir()[1:]
        todo += self.cliente("estado")[1:]
        while not eventos.empty():
            todo.append(eventos.get())
        todo.append((self.rutas.estado / "historial.jsonl").read_text())
        self.assertGreater(len(todo), 10)
        self.assertNotIn(CLAVE, "\n".join(todo))

    def test_la_clave_se_tapa_aunque_cambien_las_mayusculas(self):
        self.pedir(llamada(CLAVE), llamada("abrir_web", url=f"https://{CLAVE}.com/"))
        for variante in (CLAVE.lower(), CLAVE.capitalize().replace("_", " ")):
            tapado = self.servicio.serializar(f"a {variante} b")
            self.assertEqual(tapado, '"a [clave] b"')

    def test_clave_mal_formada_no_se_muestra(self):
        self.rutas.clave.write_text("clave\nrara")
        codigo, salida, errores = self.pedir()
        self.assertEqual(codigo, 1)
        self.assertIn("La clave de Gemini tiene un formato inválido", errores)
        self.assertNotIn("rara", salida + errores)

    def test_clave_abierta_despues_de_arrancar(self):
        self.arrancar()
        self.rutas.clave.chmod(0o644)
        codigo, salida, errores = self.pedir(llamada("volumen", direccion="subir"))
        self.assertEqual((codigo, salida), (1, ""))
        self.assertIn(f"chmod 600 {self.rutas.clave}", errores)
        self.assertEqual((self.gemini.pedidos, self.corridos), ([], []))

    def test_historial(self):
        self.pedir(llamada("brillo", direccion="bajar"), texto="bajá el brillo")
        (linea,) = self.historial()
        self.assertEqual(linea["texto"], "bajá el brillo")
        self.assertEqual(linea["llamadas"], [
            {"accion": "brillo", "argumentos": {"direccion": "bajar"}, "estado": "hecho", "detalle": ""}])
        self.assertTrue(linea["ok"])
        self.assertIsInstance(linea["segundos"], float)
        self.pedir(texto="otra")
        self.assertEqual([l["texto"] for l in self.historial()], ["bajá el brillo", "otra"])
        self.assertEqual((self.rutas.estado / "historial.jsonl").stat().st_mode & 0o777, 0o600)

    def test_historial_con_tope_conserva_lo_mas_nuevo(self):
        self.arrancar()
        self.servicio.max_historial = 2000
        archivo = self.rutas.estado / "historial.jsonl"
        for n in range(40):
            self.pedir(texto=f"orden {n}")
            self.assertLessEqual(archivo.stat().st_size, 2000)
        numeros = [int(l["texto"].split()[1]) for l in self.historial()]
        self.assertGreater(len(numeros), 1)
        self.assertEqual(numeros, list(range(numeros[0], 40)))
        self.assertEqual(archivo.stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in self.rutas.estado.iterdir()], ["historial.jsonl"])

    def test_socket_solo_para_el_usuario(self):
        self.arrancar()
        self.assertEqual(self.rutas.socket.stat().st_mode & 0o777, 0o600)

    def test_no_imprime_secuencias_de_control(self):
        _, salida, _ = self.pedir(llamada("abrir_app", nombre="x\x1b[2J\ny"))
        self.assertNotIn("\x1b", salida)
        self.assertEqual(len(salida.splitlines()), 1)


def escuchado(texto):
    return llamada("escuchado", texto=texto)


class Voz(Base):
    def setUp(self):
        super().setUp()
        self.arrancar()
        self.cola = self.servicio.suscribir()
        self.cola.get()

    def hasta_reposo(self):
        """Eventos hasta que el servicio queda libre."""
        eventos = []
        while not eventos or eventos[-1]["estado"] != "reposo":
            eventos.append(json.loads(self.cola.get(timeout=5)))
        return eventos

    def decir(self, *partes):
        self.gemini.partes = list(partes)
        self.assertEqual(self.cliente("grabar", "iniciar")[::2], (0, ""))
        self.assertEqual(self.cliente("grabar", "terminar")[::2], (0, ""))
        return self.hasta_reposo()

    def sin_clips(self):
        self.assertEqual(list(self.raiz.glob("*.wav")), [])

    def test_apretar_y_soltar(self):
        eventos = self.decir(escuchado("Bajá el brillo."), llamada("brillo", direccion="bajar"))
        self.assertEqual([e["estado"] for e in eventos],
                         ["escuchando", "pensando", "entendido", "ejecutando", "listo", "reposo"])
        self.assertEqual(eventos[2]["texto"], "Bajá el brillo.")
        self.assertEqual(eventos[4]["oido"], "Bajá el brillo.")
        self.assertEqual(len(self.corridos), 1)
        self.assertEqual(self.grabador.modos, [0o600])
        self.assertEqual(self.grabador.clips[0].parent, self.rutas.socket.parent)
        self.assertEqual(self.grabador.parados, self.grabador.clips)
        self.sin_clips()
        (linea,) = self.historial()
        self.assertEqual((linea["texto"], linea["origen"], linea["ok"]), ("Bajá el brillo.", "voz", True))
        self.assertEqual([l["accion"] for l in linea["llamadas"]], ["brillo"])

    def test_pedido_con_audio(self):
        self.decir(escuchado("hola"))
        cuerpo = self.gemini.pedidos[0][0]
        audio = cuerpo["contents"][0]["parts"][0]["inlineData"]
        self.assertEqual(audio["mimeType"], "audio/wav")
        self.assertEqual(base64.b64decode(audio["data"])[:4], b"RIFF")
        con_audio = [f["name"] for f in cuerpo["tools"][0]["functionDeclarations"]]
        self.pedir(texto="hola")
        por_texto = [f["name"] for f in self.gemini.pedidos[1][0]["tools"][0]["functionDeclarations"]]
        self.assertEqual(sorted(con_audio), sorted(por_texto + ["escuchado"]))
        self.assertEqual(len(self.gemini.pedidos), 2)

    def test_solo_escuchado_es_no_entendi(self):
        eventos = self.decir(escuchado("hola"))
        self.assertEqual(eventos[-2]["estado"], "error")
        self.assertEqual(eventos[-2]["texto"], "No entendí qué hacer. No hice nada.")
        self.assertEqual(self.corridos, [])
        self.assertEqual(self.avisos, [("Pixel: «hola»", "No entendí qué hacer. No hice nada.")])

    def test_la_guardia_tambien_vale_para_la_voz(self):
        self.decir(escuchado("x"), llamada("borrar_todo"), llamada("brillo", direccion="x"))
        self.assertEqual(self.corridos, [])
        self.assertEqual([l["estado"] for l in self.historial()[0]["llamadas"]], ["rechazado"] * 2)

    def test_clip_corto_se_ignora(self):
        self.grabador.segundos = 0.29
        eventos = self.decir(llamada("brillo", direccion="bajar"))
        self.assertEqual([e["estado"] for e in eventos], ["escuchando", "reposo"])
        self.assertEqual((self.gemini.pedidos, self.corridos, self.avisos), ([], [], []))
        self.sin_clips()

    def test_corta_solo_a_los_30_segundos_y_envia(self):
        limites = []

        def esperar(_, segundos):
            limites.append(segundos)
            return False
        self.esperar_grabacion = esperar
        self.gemini.partes = [escuchado("subí"), llamada("volumen", direccion="subir")]
        self.cliente("grabar", "iniciar")
        self.assertEqual(self.hasta_reposo()[-2]["estado"], "listo")
        self.assertEqual((limites, len(self.corridos)), ([30], 1))
        self.assertEqual(len(self.grabador.parados), 1)
        self.sin_clips()
        # Soltar la tecla después no hace nada más.
        self.assertEqual(self.cliente("grabar", "terminar")[0], 0)
        self.assertEqual(len(self.gemini.pedidos), 1)

    def test_el_clip_se_borra_si_falla(self):
        self.gemini.error = OSError()
        eventos = self.decir()
        self.assertIn("No hay conexión con Gemini", eventos[-2]["texto"])
        self.sin_clips()
        self.assertIn("No hay conexión con Gemini", self.avisos[0][1])
        self.assertEqual(self.historial()[0]["origen"], "voz")

    def test_grabacion_ilegible_se_avisa_y_se_borra(self):
        self.grabador.segundos = None  # pw-record no escribió nada
        self.servicio._reloj = iter([0, 2]).__next__  # dos segundos con la tecla apretada
        eventos = self.decir()
        self.assertEqual([e["estado"] for e in eventos], ["escuchando", "error", "reposo"])
        self.assertIn("No se pudo grabar", eventos[1]["texto"])
        self.assertEqual(self.gemini.pedidos, [])
        self.assertIn("No se pudo grabar", self.avisos[0][1])
        self.sin_clips()

    def test_si_no_se_puede_grabar_se_avisa(self):
        self.grabador.error = rh.Fallo("pw-record no está instalado")
        codigo, salida, errores = self.cliente("grabar", "iniciar")
        self.assertEqual((codigo, salida), (1, ""))
        self.assertIn("pw-record no está instalado", errores)
        self.assertIn("pw-record no está instalado", self.avisos[0][1])
        self.sin_clips()
        self.assertEqual(self.cliente("grabar", "terminar")[0], 0)

    def test_iniciar_dos_veces_y_terminar_sin_grabar(self):
        self.assertEqual(self.cliente("grabar", "terminar"), (0, "No se estaba grabando.\n", ""))
        self.cliente("grabar", "iniciar")
        self.assertEqual(self.cliente("grabar", "iniciar"), (0, "Ya se estaba grabando.\n", ""))
        self.assertEqual(len(self.grabador.clips), 1)
        self.cliente("grabar", "terminar")
        self.hasta_reposo()
        self.assertEqual(self.cliente("grabar", "terminar")[0], 0)
        self.assertEqual(len(self.gemini.pedidos), 1)

    def test_soltar_que_llega_antes_que_apretar_no_deja_el_microfono_abierto(self):
        for accion, momento in (("terminar", 20.0), ("iniciar", 19.9)):
            (respuesta,) = rh.hablar(self.rutas.socket, {"orden": "grabar", "accion": accion, "momento": momento})
            self.assertTrue(respuesta["ok"])
        self.assertEqual(self.grabador.clips, [])
        rh_nuevo = list(rh.hablar(self.rutas.socket, {"orden": "grabar", "accion": "iniciar", "momento": 21.0}))
        self.assertTrue(rh_nuevo[0]["ok"])
        self.assertEqual(len(self.grabador.clips), 1)
        self.cliente("grabar", "terminar")
        self.hasta_reposo()

    def test_soltar_y_apretar_en_el_mismo_instante(self):
        for accion in ("terminar", "iniciar"):
            list(rh.hablar(self.rutas.socket, {"orden": "grabar", "accion": accion, "momento": 20.0}))
        self.addCleanup(self.servicio.cerrar)
        self.assertEqual(self.grabador.clips, [])

    def test_grabar_en_la_cuenta_no_cancela_nada(self):
        en_cuenta, seguir = threading.Event(), threading.Event()

        def esperar(evento, _):
            en_cuenta.set()
            seguir.wait(5)
            return evento.is_set()
        self.servicio._esperar = esperar
        self.gemini.partes = [llamada("suspender")]
        hilo = threading.Thread(target=lambda: list(
            rh.hablar(self.rutas.socket, {"orden": "pedir", "texto": "x", "simular": False})))
        hilo.start()
        self.assertTrue(en_cuenta.wait(5))
        self.grabador.segundos = 0.1
        self.cliente("grabar", "iniciar")
        self.cliente("grabar", "terminar")
        seguir.set()
        hilo.join(5)
        self.assertEqual(self.corridos, [["systemctl", "suspend"]])

    def test_mientras_graba_no_dice_reposo(self):
        self.cliente("grabar", "iniciar")
        self.pedir(llamada("volumen", direccion="subir"))
        self.assertIn("escuchando", self.cliente("estado")[1])
        self.cliente("grabar", "terminar")
        self.hasta_reposo()

    def test_aviso_con_lo_oido_y_el_resultado(self):
        self.decir(escuchado("Bajá\nel brillo"), llamada("brillo", direccion="bajar"))
        self.assertEqual(self.avisos, [("Pixel: «Bajá el brillo»", "Brillo al 45 %")])

    def test_aviso_de_una_falla_con_el_detalle(self):
        self.decir(escuchado("x"), llamada("nada", a="b"))
        self.assertEqual(self.avisos, [("Pixel: «x»", "Nada: no lo hice, esa acción no está en la lista\n"
                                               "nada (a: b): rechazado, esa acción no está en la lista")])

    def test_suspender_por_voz_avisa_como_cancelar(self):
        self.decir(escuchado("suspendete"), llamada("suspender"))
        self.assertEqual(len(self.avisos), 2)
        self.assertEqual(self.avisos[0][0], "Pixel: «suspendete»")
        self.assertIn("rh-asistente cancelar", self.avisos[0][1])

    def test_la_cuenta_de_una_orden_escrita_se_avisa_si_no_hay_robot_a_la_vista(self):
        self.pedir(llamada("suspender"), texto="suspendete")
        self.assertEqual(self.avisos, [
            ("Pixel: «suspendete»", "Suspendo en 5 segundos. Para cancelar: rh-asistente cancelar")])
        self.avisos.clear()
        cola = self.servicio.suscribir(lambda: True)  # un robot a la vista
        self.pedir(llamada("suspender"), texto="suspendete")
        self.servicio.desuscribir(cola)
        self.assertEqual(self.avisos, [])

    def test_por_texto_no_hay_aviso(self):
        self.pedir(llamada("brillo", direccion="bajar"))
        self.assertEqual(self.avisos, [])
        self.assertEqual(self.historial()[0]["origen"], "texto")

    def test_pedir_con_un_archivo_de_audio(self):
        clip = self.raiz / "prueba.WAV"
        escribir_wav(clip, 1)
        self.gemini.partes = [escuchado("Bajá el brillo"), llamada("brillo", direccion="bajar")]
        codigo, salida, _ = self.cliente("pedir", "--simular", "--audio", str(clip))
        self.assertEqual(codigo, 0)
        self.assertEqual(salida.splitlines()[0], "Escuché: «Bajá el brillo»")
        self.assertIn("simulado", salida)
        self.assertIn("inlineData", self.gemini.pedidos[0][0]["contents"][0]["parts"][0])
        self.assertTrue(clip.exists())  # es del usuario: no se borra
        self.assertEqual((self.corridos, self.avisos), ([], []))

    def test_audio_malo_no_se_envia(self):
        texto = self.raiz / "nota.txt"
        texto.write_text("privado")
        largo = self.raiz / "largo.wav"
        escribir_wav(largo, 40)
        for ruta in (texto, largo, self.raiz / "no-existe.wav"):
            codigo, _, errores = self.cliente("pedir", "--audio", str(ruta))
            self.assertEqual(codigo, 1)
            self.assertNotIn("privado", errores)
        self.assertEqual(self.gemini.pedidos, [])

    def test_audio_corto_tiene_su_mensaje(self):
        clip = self.raiz / "corto.wav"
        escribir_wav(clip, 0.1)
        codigo, _, errores = self.cliente("pedir", "--audio", str(clip))
        self.assertEqual(codigo, 1)
        self.assertIn("demasiado corto", errores)
        self.assertNotIn("hasta 30 segundos", errores)
        self.assertEqual(self.gemini.pedidos, [])

    def test_wav_danado(self):
        danado = bytes.fromhex(
            "5249464624ff000057415645666d74201000880001000100803e0000007d0000"
            "0200100064617461007d0000000000fe") + b"\0" * 350
        self.assertIsNone(rh.segundos_de_wav(danado))
        clip = self.raiz / "danado.wav"
        clip.write_bytes(danado)
        codigo, _, errores = self.cliente("pedir", "--audio", str(clip))
        self.assertEqual(codigo, 1)
        self.assertIn("El audio tiene que ser un archivo WAV", errores)

    def test_cerrar_justo_despues_de_soltar_no_deja_el_clip(self):
        real = self.grabador.terminar

        def lento(proceso):
            time.sleep(0.2)
            real(proceso)
        self.grabador.terminar = lento
        self.gemini.partes = [escuchado("x"), llamada("volumen", direccion="subir")]
        self.cliente("grabar", "iniciar")
        self.cliente("grabar", "terminar")
        self.servicio.cerrar()
        self.assertEqual(list(self.raiz.glob("rh-asistente-voz-*")), [])
        time.sleep(0.05)
        self.assertEqual((self.gemini.pedidos, self.corridos), ([], []))
        # Y ya no se puede volver a abrir el micrófono.
        self.assertEqual(self.cliente("grabar", "iniciar")[0], 1)
        self.assertEqual(len(self.grabador.clips), 1)

    def test_al_arrancar_corta_la_grabacion_que_quedo_abierta(self):
        def proceso(clip, nombre="pw-record"):
            """Un proceso inofensivo que en la lista de procesos parece pw-record."""
            hijo = subprocess.Popen([nombre, "-c", "import time; time.sleep(20)", str(clip)],
                                    executable=sys.executable)
            self.addCleanup(hijo.wait)
            self.addCleanup(hijo.kill)
            return hijo
        clips = [self.raiz / f"rh-asistente-voz-{n}.wav" for n in range(5)]
        nuestro = proceso(clips[0])
        ajenos = [proceso(self.raiz / "otro.wav"), proceso(clips[2], "editor")]
        for clip, pid in zip(clips, (nuestro.pid, ajenos[0].pid, ajenos[1].pid, "x", 2 ** 22 + 1)):
            clip.touch()
            clip.with_suffix(".pid").write_text(str(pid))
        self.servicio.limpiar_clips()
        self.assertEqual(nuestro.wait(5), -9)
        self.assertEqual([a.poll() for a in ajenos], [None, None])
        self.assertEqual(list(self.raiz.glob("rh-asistente-voz-*")), [])

    def test_guarda_el_pid_mientras_graba(self):
        self.grabador.empezar = lambda ruta: (escribir_wav(ruta, 1), mock.Mock(pid=4321))[1]
        self.gemini.partes = [escuchado("x")]
        self.cliente("grabar", "iniciar")
        (archivo,) = self.raiz.glob("rh-asistente-voz-*.pid")
        self.assertEqual(archivo.read_text(), "4321")
        self.assertEqual(archivo.stat().st_mode & 0o777, 0o600)
        self.cliente("grabar", "terminar")
        self.hasta_reposo()
        self.assertEqual(list(self.raiz.glob("rh-asistente-voz-*")), [])

    def test_cerrar_el_servicio_corta_la_grabacion(self):
        self.cliente("grabar", "iniciar")
        self.servicio.cerrar()
        self.assertEqual(len(self.grabador.parados), 1)
        self.sin_clips()
        self.assertEqual(self.gemini.pedidos, [])

    def test_clip_abandonado_se_borra_al_arrancar(self):
        (self.raiz / "rh-asistente-voz-9.wav").touch()
        (self.raiz / "ajeno.wav").touch()
        self.servicio.limpiar_clips()
        self.assertEqual([p.name for p in self.raiz.glob("*.wav")], ["ajeno.wav"])


class Avisos(unittest.TestCase):
    """Con subprocess reemplazado: no se manda ninguna notificación."""

    def test_reemplaza_la_anterior_y_escapa_el_texto(self):
        with mock.patch.object(rh.subprocess, "run") as run:
            run.return_value.stdout = "42\n"
            avisador = rh.Avisador()
            avisador("«a»", "x <b> & y\\n")
            avisador("«b»", "-z")
        primero, segundo = (c.args[0] for c in run.call_args_list)
        self.assertEqual(primero[0], "notify-send")
        self.assertEqual(primero[-3:], ["--", "«a»", "x &lt;b&gt; &amp; y\\\\n"])
        self.assertFalse([a for a in primero if a.startswith("--replace-id")])
        self.assertIn("--replace-id=42", segundo)

    def test_un_aviso_que_falla_no_molesta(self):
        with (mock.patch.object(rh.subprocess, "run", side_effect=FileNotFoundError),
              contextlib.redirect_stderr(io.StringIO())):
            rh.Avisador()("a", "b")

    def test_se_apagan_con_una_variable(self):
        with mock.patch.object(rh.subprocess, "run") as run:
            with mock.patch.dict(os.environ, {"RH_ASISTENTE_AVISOS": "0"}):
                rh.avisador_del_entorno()("a", "b")
            run.assert_not_called()
            run.return_value.stdout = "1"
            with mock.patch.dict(os.environ):
                os.environ.pop("RH_ASISTENTE_AVISOS", None)
                rh.avisador_del_entorno()("a", "b")
            run.assert_called_once()


class Grabador(unittest.TestCase):
    """Con subprocess reemplazado: no se abre el micrófono."""

    def test_comando_y_corte(self):
        with mock.patch.object(rh.subprocess, "Popen") as popen:
            grabador = rh.Grabador()
            proceso = grabador.empezar(Path("/x/a.wav"))
            grabador.terminar(proceso)
        argv = popen.call_args.args[0]
        self.assertEqual((argv[0], argv[-1]), ("pw-record", "/x/a.wav"))
        self.assertIn("--rate 16000 --channels 1", " ".join(argv))
        # Si el servicio muere, pw-record corta solo.
        self.assertGreaterEqual(int(argv[argv.index("--sample-count") + 1]), 30 * 16000)
        proceso.send_signal.assert_called_once_with(rh.signal.SIGINT)
        proceso.wait.assert_called()

    def test_sin_pw_record(self):
        with mock.patch.object(rh.subprocess, "Popen", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(rh.Fallo, "pw-record no está instalado"):
                rh.Grabador().empezar(Path("/x/a.wav"))


class EstadoYEventos(Base):
    def test_estado(self):
        self.arrancar()
        codigo, salida, _ = self.cliente("estado")
        self.assertEqual(codigo, 0)
        self.assertIn("Pixel está en marcha", salida)
        self.assertIn("reposo", salida)

    def test_eventos_de_una_orden(self):
        self.gemini.partes = [llamada("suspender")]
        self.arrancar()
        with socket.socket(socket.AF_UNIX) as conexion:
            conexion.settimeout(5)
            conexion.connect(str(self.rutas.socket))
            conexion.sendall(b'{"orden": "eventos"}\n')
            lineas = conexion.makefile()
            estados = [json.loads(lineas.readline())]
            self.cliente("pedir", "suspendete")
            while len(estados) == 1 or estados[-1]["estado"] != "reposo":
                estados.append(json.loads(lineas.readline()))
        self.assertEqual([e["estado"] for e in estados],
                         ["reposo", "pensando"] + ["confirmando"] * 5 + ["ejecutando", "listo", "reposo"])
        self.assertEqual([e["segundos"] for e in estados if e["estado"] == "confirmando"], [5, 4, 3, 2, 1])

    def conectar_robot(self, pedido=b'{"orden": "eventos", "cliente": "robot"}\n'):
        conexion = socket.socket(socket.AF_UNIX)
        self.addCleanup(conexion.close)
        conexion.settimeout(5)
        conexion.connect(str(self.rutas.socket))
        conexion.sendall(pedido)
        lineas = conexion.makefile()
        self.addCleanup(lineas.close)
        self.assertEqual(json.loads(lineas.readline()), {"estado": "reposo"})
        return conexion, lineas

    def decir(self, *partes):
        """Orden hablada; vuelve cuando el servicio terminó, también de notificar."""
        self.gemini.partes = list(partes)
        antes = set(threading.enumerate())
        self.cliente("grabar", "iniciar")
        nuevos = set(threading.enumerate()) - antes  # el que sigue la grabación hasta el final
        self.cliente("grabar", "terminar")
        for hilo in nuevos:
            hilo.join(5)
            self.assertFalse(hilo.is_alive())

    def test_con_el_robot_conectado_no_notifica_y_al_irse_vuelve(self):
        self.arrancar()
        orden = (escuchado("bajá el brillo"), llamada("brillo", direccion="bajar"))
        primero, segundo = self.conectar_robot(), self.conectar_robot()
        self.decir(*orden)
        self.assertEqual(self.avisos, [])
        self.assertEqual(len(self.corridos), 1)
        primero[1].close()
        primero[0].close()
        self.decir(*orden)
        self.assertEqual(self.avisos, [])  # queda el otro
        segundo[1].close()
        segundo[0].close()
        self.decir(*orden)
        self.assertEqual(self.avisos, [("Pixel: «bajá el brillo»", "Brillo al 45 %")])

    def test_robot_que_se_fue_sin_eventos_de_por_medio_no_tapa_el_aviso(self):
        self.arrancar()
        conexion, lineas = self.conectar_robot()
        lineas.close()
        conexion.close()
        self.servicio._notificar("", "prueba")
        self.assertEqual(self.avisos, [("Pixel", "prueba")])

    def test_robot_tapado_vuelve_a_notificar_y_a_la_vista_deja(self):
        self.arrancar()
        conexion, _ = self.conectar_robot()
        orden = (escuchado("suspendete"), llamada("suspender"))
        conexion.sendall(b'{"visible": false}\n')
        self.decir(*orden)
        self.assertEqual(self.avisos, [
            ("Pixel: «suspendete»", "Suspendo en 5 segundos. Para cancelar: rh-asistente cancelar"),
            ("Pixel: «suspendete»", "Suspendí la PC")])
        self.avisos.clear()
        conexion.sendall(b'{"visible": true}\n')
        self.decir(*orden)
        self.assertEqual(self.avisos, [])
        conexion.sendall(b'{"visible": true}\n{"visible": fal')  # a medias: vale lo último completo
        self.decir(*orden)
        self.assertEqual(self.avisos, [])
        conexion.sendall(b'se}\n')
        self.decir(*orden)
        self.assertEqual(len(self.avisos), 2)

    def test_con_un_robot_tapado_y_otro_a_la_vista_no_notifica(self):
        self.arrancar()
        self.conectar_robot()[0].sendall(b'{"visible": false}\n')
        self.conectar_robot()
        self.decir(escuchado("bajá el brillo"), llamada("brillo", direccion="bajar"))
        self.assertEqual(self.avisos, [])

    def test_mensajes_raros_del_robot_no_cambian_nada(self):
        self.arrancar()
        conexion, _ = self.conectar_robot()
        conexion.sendall(b'hola\n[1]\n\xff\n{"visible": 0}\n{"otra": false}\n')
        self.decir(escuchado("bajá el brillo"), llamada("brillo", direccion="bajar"))
        self.assertEqual(self.avisos, [])

    def test_si_lo_tapan_en_medio_de_la_cuenta_avisa_una_vez_con_lo_que_queda(self):
        esperas = []

        def esperar(evento, segundos):
            esperas.append(segundos)
            if len(esperas) == 2:
                conexion.sendall(b'{"visible": false}\n')
            return evento.is_set()
        self.esperar = esperar
        self.arrancar()
        conexion, _ = self.conectar_robot()
        self.decir(escuchado("suspendete"), llamada("suspender"))
        self.assertEqual(self.avisos, [
            ("Pixel: «suspendete»", "Suspendo en 3 segundos. Para cancelar: rh-asistente cancelar"),
            ("Pixel: «suspendete»", "Suspendí la PC")])

    def test_mirar_los_eventos_en_la_terminal_no_apaga_los_avisos(self):
        self.arrancar()
        self.conectar_robot(b'{"orden": "eventos"}\n')
        self.decir(escuchado("bajá el brillo"), llamada("brillo", direccion="bajar"))
        self.assertEqual(len(self.avisos), 1)

    def test_suscripcion_con_un_cliente_desconocido_se_rechaza(self):
        self.arrancar()
        for cliente in ("otro", 1, None, ["robot"]):
            self.assertEqual(list(rh.hablar(self.rutas.socket, {"orden": "eventos", "cliente": cliente})),
                             [{"tipo": "resultado", "ok": False, "error": True, "texto": "Pedido mal formado."}])

    def test_el_evento_final_dice_si_se_cancelo(self):
        llega = True

        def esperar(evento, segundos):
            if llega:
                self.servicio.cancelar()
            return evento.is_set()
        self.esperar = esperar
        self.arrancar()
        self.gemini.partes = [llamada("suspender")]
        for llega, cancelada in ((True, True), (False, None)):
            cola = self.servicio.suscribir()
            self.cliente("pedir", "suspendete")
            eventos = []
            while not cola.empty():
                eventos.append(json.loads(cola.get()))
            self.servicio.desuscribir(cola)
            self.assertEqual(eventos[-2].get("cancelada"), cancelada, eventos)

    def test_segundo_servicio_no_pisa_al_primero(self):
        self.arrancar()
        with self.assertRaisesRegex(rh.ErrorConfig, "Ya hay un servicio"):
            rh.crear_servidor(self.servicio)
        self.assertEqual(self.cliente("estado")[0], 0)

    def test_socket_abandonado_se_reemplaza(self):
        with socket.socket(socket.AF_UNIX) as viejo:
            viejo.bind(str(self.rutas.socket))
        self.arrancar()
        self.assertEqual(self.cliente("estado")[0], 0)


class ListaDeAcciones(unittest.TestCase):
    def cargar(self, texto):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "acciones.toml"
            ruta.write_text(texto)
            return rh.cargar_acciones(ruta)

    def accion(self, comando, nivel="directo", extra=""):
        return self.cargar(f'[x]\ndescripcion = "x"\nnivel = "{nivel}"\ncomando = {json.dumps(comando)}\n{extra}')

    def test_se_niega_a_cargar_comandos_de_administrador(self):
        for comando in (["sudo", "ls"], ["/usr/bin/pkexec", "ls"], ["env", "doas", "ls"], ["su", "-c", "ls"],
                        ["programa", "--con=sudo ls"]):
            with self.assertRaisesRegex(rh.ErrorConfig, "administrador", msg=comando):
                self.accion(comando)
        # También si llega por una opción o por un comando alternativo.
        for extra in ('[x.argumentos.a]\ntipo = "opcion"\nopciones = ["sudo"]\ndescripcion = "a"',
                      '[x.argumentos.a]\ntipo = "app"\ndescripcion = "a"\nopcional = true\n'
                      '[x.comando_con]\na = ["sudo", "{a}"]'):
            with self.assertRaisesRegex(rh.ErrorConfig, "administrador"):
                self.accion(["ls"], extra=extra)
        self.accion(["suma", "resumen"])

    def test_se_niega_a_cargar_variantes_y_shells(self):
        for programa in ("sudo-rs", "su-rs"):
            with self.assertRaisesRegex(rh.ErrorConfig, "administrador", msg=programa):
                self.accion([programa, "x"])
        for shell in ("sh", "bash", "rbash", "dash", "zsh", "fish", "ksh", "csh", "tcsh", "busybox"):
            for comando in ([shell], ["env", f"/bin/{shell}"], ["kitty", "-e", f"{shell} -c x"]):
                with self.assertRaisesRegex(rh.ErrorConfig, "intérprete", msg=comando):
                    self.accion(comando)
        with self.assertRaisesRegex(rh.ErrorConfig, "intérprete"):
            self.accion(["env", "{a}"], extra=(
                '[x.argumentos.a]\ntipo = "opcion"\nopciones = ["bash"]\ndescripcion = "a"'))

    def test_programa_prohibido_armado_con_argumentos_se_rechaza(self):
        def preparar(comando, argumento, valor):
            acciones = self.accion(comando, extra=f'[x.argumentos.q]\ndescripcion = "q"\n{argumento}')
            return rh.Guardia(acciones, [], Path("/nada")).preparar("x", {"q": valor})[1][0]
        libre = 'tipo = "texto"\npatron = ".*"'
        casos = [(["env", "s{q}"], 'tipo = "opcion"\nopciones = ["udo"]', "udo")]
        casos += [(["env", "{q}"], libre, valor) for valor in (
            "sudo", "/usr/bin/sudo", "su-rs", "bash", "/bin/tcsh", "bash -c x", " sudo x", "'bash' -c x")]
        for caso in casos:
            with self.assertRaisesRegex(rh.Rechazo, "no se permite", msg=caso):
                preparar(*caso)
        self.assertEqual(preparar(["env", "{q}"], libre, "resumen de su casa"), ["env", "resumen de su casa"])

    def test_se_niega_a_cargar_lo_que_mata_procesos(self):
        for comando in (["kill", "1"], ["/usr/bin/pkill", "firefox"], ["killall", "firefox"], ["hyprctl", "kill"],
                        ["env", "pkill", "x"], ["kitty", "-e", "killall x"],
                        ["hyprctl", "dispatch", "hl.dsp.window.kill()"],
                        ["hyprctl", "dispatch", 'hl.dsp.exec_cmd("pkill x")'],
                        ["hyprctl", "dispatch", "hl.dsp.window.signal({ signal = 9 })"],
                        ["hyprctl", "dispatch", "forcekillactive"]):
            with self.assertRaisesRegex(rh.ErrorConfig, "a la fuerza", msg=comando):
                self.accion(comando)
        with self.assertRaisesRegex(rh.ErrorConfig, "a la fuerza"):
            self.accion(["env", "{a}"], extra=(
                '[x.argumentos.a]\ntipo = "opcion"\nopciones = ["kill"]\ndescripcion = "a"'))
        self.accion(["skillet", "--buscar=kill bill"])

    def test_hyprctl_solo_para_cerrar_ventanas(self):
        ventana = '[x.argumentos.v]\ntipo = "ventana"\ndescripcion = "v"\n'
        cerrar = 'hl.dsp.window.close({ window = "address:{v}" })'
        self.accion(["hyprctl", "dispatch", cerrar], extra=ventana)
        for comando in (['hyprctl', 'dispatch', 'hl["dsp"].window["ki" .. "ll"]()'],
                        ["hyprctl", "--batch", "dispatch killactive"], ["hyprctl", "dispatch", "exec foot"],
                        ["hyprctl", "eval", "x"], ["hyprctl", "dispatch", "hl.dsp.exit()"], ["hyprctl", "reload"],
                        ["/usr/bin/hyprctl", "dispatch", cerrar], ["env", "hyprctl", "dispatch", cerrar],
                        ["kitty", "-e", "hyprctl reload"], ["hyprctl", "dispatch", cerrar, "x"],
                        ["hyprctl", "dispatch", cerrar.replace("close", "move")]):
            for extra in (ventana, ""):
                completo = comando if any("{v}" in p for p in comando) or not extra else [*comando, "{v}"]
                if extra or "{v}" not in "".join(completo):
                    with self.assertRaisesRegex(rh.ErrorConfig, "con hyprctl solo", msg=completo):
                        self.accion(completo, extra=extra)
        with self.assertRaisesRegex(rh.ErrorConfig, "con hyprctl solo"):  # otro tipo no sale del sistema
            self.accion(["hyprctl", "dispatch", cerrar], extra=ventana.replace('"ventana"', '"url"'))
        with self.assertRaisesRegex(rh.ErrorConfig, "con hyprctl solo"):
            self.accion(["env", "{a}"], extra=(
                '[x.argumentos.a]\ntipo = "opcion"\nopciones = ["hyprctl"]\ndescripcion = "a"'))

    def test_argumento_ventana_mal_usado_no_carga(self):
        ventana = '[x.argumentos.v]\ntipo = "ventana"\ndescripcion = "v"\n'
        self.accion(["ls", "{v}"], extra=ventana)
        for comando, extra in ((["ls"], ventana), (["ls", "{v}"], ventana + "opcional = true\n"),
                               (["ls", "{v}", "{w}"], ventana + ventana.replace("argumentos.v", "argumentos.w"))):
            with self.assertRaisesRegex(rh.ErrorConfig, "ventana|siempre", msg=comando):
                self.accion(comando, extra=extra)

    def test_frases_mal_escritas_no_cargan(self):
        opcional = '\n[x.argumentos.a]\ntipo = "url"\nopcional = true\ndescripcion = "a"\n'
        for extra in ('frase = 5', 'frase = "Abrí {no}"', 'frase = "Abrí {a}"' + opcional,
                      'frase_cuenta = "En {segundos}"', opcional + '[x.frase_con]\nb = "x"',
                      '[x.argumentos.cuenta]\ntipo = "url"\ndescripcion = "a"',
                      '[x.argumentos.volumen_actual]\ntipo = "url"\ndescripcion = "a"'):
            with self.assertRaises(rh.ErrorConfig, msg=extra):
                self.accion(["ls"], extra=extra)
        self.accion(["ls"], extra='frase = "Listé, brillo {brillo_actual}"\nfrase_cuenta = "En {cuenta}"'
                    + opcional + '[x.frase_con]\na = "Abrí {a}"')

    def test_el_nivel_en_la_frase_pide_un_porcentaje_entero(self):
        texto = '[x.argumentos.porcentaje]\ntipo = "texto"\npatron = ".*"\ndescripcion = "a"\n'
        opcional = texto + 'opcional = true\n[x.frase_con]\nporcentaje = "{volumen_actual}"'
        for extra in ('frase = "{brillo_actual}"\n' + texto, opcional):
            with self.assertRaisesRegex(rh.ErrorConfig, "entero"):
                self.accion(["ls"], extra=extra)
        self.accion(["ls"], extra='frase = "Listo"\n' + texto)

    def test_accion_sin_frase_tiene_una_por_defecto(self):
        accion = self.accion(["ls"], nivel="confirmar")["x"]
        self.assertEqual(rh.frase({"accion": "cerrar_todo", "argumentos": {}, "estado": "hecho", "detalle": ""}),
                         "Cerrar todo: hecho")
        self.assertEqual(accion.anuncio(5), "X en 5 segundos")
        self.assertEqual(accion.anuncio(1), "X en 1 segundo")

    def test_argumento_del_comando_segun_solo_puede_faltar_si_hay_otro_comando(self):
        argumentos = ('[x]\ndescripcion = "x"\nnivel = "directo"\n[x.argumentos.d]\ntipo = "opcion"\n'
                      'opciones = ["a"]\nopcional = true\ndescripcion = "d"\n'
                      '[x.comando_segun.d]\na = ["ls"]\n')
        with self.assertRaisesRegex(rh.ErrorConfig, "obligatorio"):
            self.cargar(argumentos)
        self.cargar(argumentos + '[x.argumentos.n]\ntipo = "entero"\nminimo = 0\nmaximo = 9\nopcional = true\n'
                    'descripcion = "n"\n[x.comando_con]\nn = ["ls", "{n}"]')

    def test_se_niega_a_cargar_listas_mal_escritas(self):
        malos = {
            "intérprete": (["bash", "-c", "ls"],),
            "marcador": (["ls", "{no}"],),
            "programa": (["{a}"], "directo", '[x.argumentos.a]\ntipo = "url"\ndescripcion = "a"'),
            "nivel": (["ls"], "libre"),
            "lista de textos": ("ls -l",),
            "patron": (["ls"], "directo", '[x.argumentos.a]\ntipo = "texto"\ndescripcion = "a"'),
            "desconocida": (["ls"], "directo", "[x.argumento]"),
        }
        for mensaje, partes in malos.items():
            with self.assertRaisesRegex(rh.ErrorConfig, mensaje):
                self.accion(*partes)
        with self.assertRaises(rh.ErrorConfig):
            self.cargar("esto no es toml")

    def test_servir_informa_la_lista_mala_y_no_arranca(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta)
            (ruta / "a.toml").write_text('[x]\ndescripcion="x"\nnivel="directo"\ncomando=["sudo","ls"]')
            entorno = {"RH_ASISTENTE_SOCKET": str(ruta / "s"), "RH_ASISTENTE_ESTADO": str(ruta),
                       "RH_ASISTENTE_ACCIONES": str(ruta / "a.toml"), "HOME": carpeta}
            errores = io.StringIO()
            # Si la lista mala pasara, la prueba falla en vez de quedar escuchando.
            with (mock.patch.dict(os.environ, entorno), contextlib.redirect_stderr(errores),
                  mock.patch.object(rh, "Servidor", side_effect=AssertionError)):
                self.assertEqual(rh.main(["servir"]), 2)
            self.assertIn("administrador", errores.getvalue())
            self.assertFalse((ruta / "s").exists())

    def test_servir_no_arranca_si_otros_pueden_leer_la_clave(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta)
            clave = ruta / ".config/rh-asistente/clave"
            clave.parent.mkdir(parents=True)
            clave.write_text(CLAVE)
            entorno = {"RH_ASISTENTE_SOCKET": str(ruta / "s"), "RH_ASISTENTE_ESTADO": str(ruta),
                       "RH_ASISTENTE_ACCIONES": str(CARPETA / "acciones.toml"), "HOME": carpeta}
            for modo in (0o640, 0o604):
                clave.chmod(modo)
                errores = io.StringIO()
                with (mock.patch.dict(os.environ, entorno), contextlib.redirect_stderr(errores),
                      mock.patch.object(rh, "Servidor", side_effect=AssertionError)):
                    self.assertEqual(rh.main(["servir"]), 2)
                self.assertIn(f"chmod 600 {clave}", errores.getvalue())
                self.assertNotIn(CLAVE, errores.getvalue())

    def test_texto_y_entero(self):
        acciones = self.accion(["ls", "{t}", "{n}"], extra=(
            '[x.argumentos.t]\ntipo = "texto"\npatron = "[a-z{}-]+"\ndescripcion = "t"\n'
            '[x.argumentos.n]\ntipo = "entero"\nminimo = 1\nmaximo = 9\ndescripcion = "n"'))
        guardia = rh.Guardia(acciones, [], Path("/nada"))
        self.assertEqual(guardia.preparar("x", {"t": "{n}", "n": 3})[1][0], ["ls", "{n}", "3"])
        for malos in ({"t": "ABC", "n": 3}, {"t": "-a", "n": 3}, {"t": "a\n", "n": 3},
                      {"t": "a", "n": 10}, {"t": "a", "n": True}, {"t": "a", "n": "3"}):
            with self.assertRaises(rh.Rechazo, msg=malos):
                guardia.preparar("x", malos)


class ConexionFalsa:
    def __init__(self, estado=200, error=None, demora=0):
        self.estado, self.error, self.demora = estado, error, demora
        self.pedidos = []

    def request(self, metodo, ruta, cuerpo, cabeceras):
        self.pedidos.append((metodo, ruta, cuerpo, cabeceras))
        time.sleep(self.demora)
        if self.error:
            raise self.error

    def getresponse(self):
        return mock.Mock(status=self.estado, will_close=False, read=lambda _: b"{}")

    def connect(self):
        pass

    def close(self):
        pass


class Transporte(unittest.TestCase):
    def test_reusa_la_conexion_y_manda_la_clave_solo_en_la_cabecera(self):
        conexion = ConexionFalsa()
        fabrica = mock.Mock(return_value=conexion)
        transporte = rh.TransporteHTTPS(fabrica)
        for _ in range(2):
            self.assertEqual(transporte.enviar({"a": 1}, CLAVE), (200, b"{}"))
        self.assertEqual(fabrica.call_count, 1)
        _, ruta, cuerpo, cabeceras = conexion.pedidos[0]
        self.assertEqual(cabeceras["x-goog-api-key"], CLAVE)
        self.assertNotIn(CLAVE, ruta + str(cuerpo))
        self.assertTrue(ruta.endswith("/gemini-3.5-flash-lite:generateContent"))

    def test_reconecta_si_el_servidor_cerro_la_conexion(self):
        vieja, nueva = ConexionFalsa(), ConexionFalsa()
        transporte = rh.TransporteHTTPS(mock.Mock(side_effect=[vieja, nueva]))
        transporte.enviar({}, CLAVE)
        vieja.error = ConnectionResetError()
        self.assertEqual(transporte.enviar({}, CLAVE)[0], 200)
        self.assertEqual(len(nueva.pedidos), 1)

    def test_no_reintenta_con_una_conexion_nueva(self):
        fabrica = mock.Mock(return_value=ConexionFalsa(error=ConnectionResetError()))
        with self.assertRaises(OSError):
            rh.TransporteHTTPS(fabrica).enviar({}, CLAVE)
        self.assertEqual(fabrica.call_count, 1)

    def test_corta_al_llegar_al_limite(self):
        transporte = rh.TransporteHTTPS(lambda: ConexionFalsa(demora=0.3), limite=0.02)
        with self.assertRaises(TimeoutError):
            transporte.enviar({}, CLAVE)


class Ejecutor(unittest.TestCase):
    """Con subprocess reemplazado: no se corre ningún comando."""

    def test_corre_sin_shell_e_informa_el_error(self):
        with mock.patch.object(rh.subprocess, "Popen") as popen:
            popen.return_value.stderr = io.BytesIO()
            popen.return_value.wait.return_value = 0
            rh.ejecutar(["programa", "a; b"])
            self.assertEqual(popen.call_args.args[0], ["programa", "a; b"])
            self.assertFalse(popen.call_args.kwargs.get("shell"))
            popen.return_value.stderr = io.BytesIO()
            popen.return_value.wait.return_value = 3
            with self.assertRaisesRegex(rh.Fallo, "código 3"):
                rh.ejecutar(["programa"])
            popen.side_effect = FileNotFoundError
            with self.assertRaisesRegex(rh.Fallo, "no está instalado"):
                rh.ejecutar(["programa"])

    def test_abrir_una_app_no_guarda_lo_que_escriba(self):
        for argv in (["gio", "launch", "/x.desktop"], ["/usr/bin/gio", "open", "/x.pdf"]):
            with mock.patch.object(rh.subprocess, "Popen") as popen:
                popen.return_value.wait.return_value = 0
                rh.ejecutar(argv)
                self.assertIsNone(popen.call_args.kwargs.get("stderr"))  # va al journal
                popen.return_value.wait.return_value = 1
                with self.assertRaises(rh.Fallo) as caso:
                    rh.ejecutar(argv)
                self.assertEqual(str(caso.exception), f"{argv[0]} terminó con código 1")

    def test_el_error_trae_la_primera_linea_del_comando(self):
        def popen(argv, **opciones):
            self.assertEqual(opciones["stderr"], rh.subprocess.PIPE)
            return mock.Mock(wait=lambda timeout: 1,
                             stderr=io.BytesIO(b"\nOperation inhibited by caf\xc3\xa9\nsegunda\n"))
        with mock.patch.object(rh.subprocess, "Popen", popen):
            with self.assertRaises(rh.Fallo) as caso:
                rh.ejecutar(["systemctl", "suspend"])
        self.assertEqual(str(caso.exception), "systemctl terminó con código 1: Operation inhibited by café")


if __name__ == "__main__":
    unittest.main()
