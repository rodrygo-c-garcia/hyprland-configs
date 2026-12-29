# Guía de configuración: Hyprland + HyDE

Cómo está armada esta configuración y cómo personalizarla.

- [Lo esencial](#lo-esencial)
- [Cómo se carga](#cómo-se-carga)
- [Archivos de esta carpeta](#archivos-de-esta-carpeta)
- [Recetas](#recetas)
- [Temas y apariencia](#temas-y-apariencia)
- [Inactividad y bloqueo](#inactividad-y-bloqueo)
- [Servicios al inicio](#servicios-al-inicio)
- [Shell](#shell)
- [Git y actualizaciones de HyDE](#git-y-actualizaciones-de-hyde)
- [Problemas comunes](#problemas-comunes)
- [Atajos](#atajos)

## Lo esencial

- **Hyprland** es el compositor: ventanas, monitores, teclado y animaciones.
- **HyDE** es una capa de configuración y scripts encima: barra, menús, temas, atajos y servicios.
- **Lo propio** son las diferencias, y se escriben en dos archivos:
  - `hyprland.lua`: todo menos los atajos.
  - `keybinds-user.lua`: los atajos.

La configuración es **Lua**. Los `.conf` antiguos de Hyprland ya no se cargan.

Para aplicar y verificar cualquier cambio:

```bash
hyprctl reload && hyprctl configerrors   # sin errores = OK
```

## Cómo se carga

```
~/.config/hypr/hyprland.lua
  └─ ~/.local/share/hypr/hyde.lua
       1. variables, valores por defecto, reglas de ventana, entorno, atajos
       2. colores, tema, config.toml, animaciones, blur, shaders, layouts
       3. eventos y autostart
       4. ~/.config/hypr/hyprland.lua  →  keybinds-user.lua
       5. workflow activo, si hay uno
```

- Lo que se carga después gana. Por eso lo propio pisa a HyDE y al tema.
- La excepción es un **workflow** de HyDE: se aplica al final y puede pisar valores propios.
- En la sesión normal, `HYPRLAND_CONFIG` hace que Hyprland arranque directo por `hyde.lua`. Si esa variable falta, arranca por `hyprland.lua`, que carga HyDE. El bloque `if not hyde then ... end` distingue los dos casos. Su `return` evita que lo propio se ejecute dos veces. **No borrarlo**: sin él no se carga HyDE.

## Archivos de esta carpeta

| Archivo | Qué es | ¿Editar? |
|---|---|---|
| `hyprland.lua` | Configuración propia | Sí |
| `keybinds-user.lua` | Atajos propios | Sí |
| `hypridle.conf` | Tiempos de inactividad | Sí |
| `hyprsunset.conf` | Perfiles horarios de temperatura de color. Hoy sin valores activos | Sí |
| `hyprlock/` | Layouts de la pantalla de bloqueo | Solo agregar propios (`rh-*`) |
| `hyprlock.conf` | Apunta al layout elegido (`rh-sf-pro`) | No, se regenera |
| `mis-temas.lst` | Temas de HyDE que se conservan | Sí |
| `logos/` | Imágenes que aparecen al abrir la terminal | Sí |
| `frases.txt` | Frases que aparecen al abrir la terminal | Sí |
| `hyde-scripts/` | Copia de `~/.config/hyde/scripts/`: corrige el botón Logout | Sí, y volver a instalar |
| `rofi-adaptativo/` | Copia del script y el timer que ordenan rofi por uso reciente | Sí, y volver a instalar |
| `asistente/` | Asistente que ejecuta acciones pedidas por voz o por texto | Sí, y volver a instalar |
| `shaders/` | Filtros de pantalla que ofrece HyDE | Solo agregar propios (`rh-*`) |
| `themes/colors.conf` | Paleta del wallpaper, la usa hyprlock | No, se regenera |
| `.atl/`, `.engram`, `.pi/`, `odd/` | Datos de los agentes de código | No es de Hyprland |

Fuera de esta carpeta:

| Ruta | Qué es | ¿Editar? |
|---|---|---|
| `~/.config/pypr/config.toml` | Terminal desplegable | Sí |
| `~/.config/hyde/config.toml` | Overrides de HyDE. Hoy vacío | Sí |
| `~/.local/share/hypr/lua/` | Configuración de HyDE. Sirve como referencia de sintaxis | No, cada update la pisa |
| `~/.local/state/hyde/` | Tema y colores generados | No |

## Recetas

Van en `hyprland.lua`, salvo que se indique otra cosa.

### Agregar un atajo

En `keybinds-user.lua`:

```lua
hl.bind(MOD .. " + F1", hl.dsp.exec_cmd("brave"), {
	description = "[Personalizado] abrir Brave",
})
```

`MOD` es `SUPER`. La descripción aparece en la ayuda (`Super + /`).

### Reemplazar un atajo de HyDE

1. Buscar el atajo en `~/.local/share/hypr/lua/key_binds.lua`.
2. Volver a definir la misma combinación en `keybinds-user.lua`.
3. Copiar todos sus flags (`locked`, `release`, `repeating`...).

Si los flags no coinciden, se ejecutan los dos. `description` no cuenta como flag.

### Cambiar las apps por defecto

```lua
hyde.config.app.browser = "brave"     -- Super + B
hyde.config.app.editor = "code"       -- Super + C
hyde.config.app.explorer = "dolphin"  -- Super + E
hyde.config.app.terminal = "kitty"    -- Super + T
```

### Cambiar espacios, bordes, esquinas y blur

```lua
hl.config({
	general = { gaps_in = 5, gaps_out = 12, border_size = 3 },
	decoration = {
		rounding = 14,
		blur = { enabled = false },
	},
})
```

Pisa los valores de cualquier tema. Con Tokyo Night, los actuales son: gaps 3 y 8, borde 2, esquinas 10 y blur activo.

### Teclado y touchpad

Agregar al bloque `input` que ya existe:

```lua
hl.config({
	input = {
		kb_layout = "us,es",
		touchpad = { natural_scroll = true },
	},
})
```

`Super + K` alterna entre los layouts.

### Gestos del touchpad

| Gesto | Acción |
|---|---|
| 3 dedos, izquierda / derecha | Cambiar de workspace |
| 4 dedos, cualquier dirección | Mover el foco entre ventanas |

Se definen con `hl.gesture` en `hyprland.lua`. HyDE los trae solo dentro de sus layouts, que no se cargan si no se elige uno.

### Regla para una ventana

Primero, la clase de la ventana:

```bash
hyprctl clients | grep class
```

Después, la regla:

```lua
hl.window_rule({
	name = "calculadora-flotante",
	match = { class = "^(org.kde.kcalc)$" },
	float = true,
})
```

Hay más ejemplos en `~/.local/share/hypr/lua/window_rules.lua`.

### Monitores

```lua
hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@74.97", position = "3840x0", scale = 1 })
```

| Monitor | Estado actual |
|---|---|
| `eDP-1` (notebook) | 1920x1080 a 60 Hz en `1920x0`, configurado en `hyprland.lua` |
| `HDMI-A-1` (externo) | 1920x1080 a 74.97 Hz en `3840x0`, a la derecha de la notebook. Configurado en `hyprland.lua` |

`hyprctl monitors` muestra los monitores conectados y sus modos.

### Fijar un workspace a un monitor

```lua
hl.workspace_rule({ workspace = "1", monitor = "eDP-1" })
```

Hoy: 1 y 5 en la notebook; 2, 3 y 4 en el externo. Se cambia en el bucle de `hl.workspace_rule` de `hyprland.lua`. Sin el externo, todos pasan a la notebook.

### Iniciar un programa con la sesión

Agregarlo al bloque que ya existe:

```lua
hl.on("hyprland.start", function()
	hl.exec_cmd("/usr/bin/kdeconnect-indicator")
	hl.exec_cmd("mi-programa")
end)
```

Corre al iniciar sesión, no con `hyprctl reload`.

### Desactivar o cambiar un servicio de HyDE

```lua
hyde.config.start.applet_bluetooth = ""   -- vacío = no se inicia
```

Los nombres están en [Servicios al inicio](#servicios-al-inicio).

### Separar la configuración en más archivos

Crear, por ejemplo, `~/.config/hypr/mis-reglas.lua` y cargarlo desde `hyprland.lua`:

```lua
require("mis-reglas")
```

No usar los nombres de los módulos de HyDE: `variables`, `defaults`, `env`, `events`, `key_binds`, `window_rules`, `layer_rules`, `dynamic`, `start_up`.

## Temas y apariencia

| Qué cambiar | Atajo |
|---|---|
| Tema | `Super + Shift + T` |
| Wallpaper | `Super + Shift + W` |
| Origen de los colores (wallbash) | `Super + Shift + R` |
| Animaciones | `Super + Shift + Y` |
| Layout de Waybar | `Super + Alt + ↑ / ↓` |

- El **tema** define colores, bordes, íconos y wallpapers. El actual es Tokyo Night.
- **Wallbash** puede tomar la paleta del wallpaper en lugar de la del tema.
- Para fijar un valor sin importar el tema, escribirlo en `hyprland.lua`.

### Temperatura de color

| Atajo | Temperatura |
|---|---|
| `Super + KP_Add` | 6500 K, neutra |
| `Super + KP_Multiply` | 4200 K, cálida |
| `Super + KP_Subtract` | 2700 K, muy cálida |

La aplica `hyprsunset`.

## Inactividad y bloqueo

Valores de `hypridle.conf`, en segundos sin actividad:

| Tiempo | Acción |
|---|---|
| 60 | Baja el brillo al 1% |
| 120 | Bloquea la sesión |
| 300 | Apaga la pantalla |
| 500 | Suspende |

Además, siempre bloquea antes de suspender, también si se suspende a mano. Con el modo café activo no se cumple ningún tiempo.

Para cambiarlos, editar el `timeout` de cada bloque `listener` y reiniciar el servicio:

```bash
systemctl --user restart hyde-Hyprland-idle.service
```

### Pantalla de bloqueo

El layout activo es propio: `hyprlock/rh-sf-pro.conf`, una copia de SF Pro. Para personalizarlo, editar ese archivo. Se aplica en el próximo bloqueo (`Super + L`).

El logo es `hyprlock/rh-logo.png` (Tux). Para cambiarlo, reemplazar esa imagen por otra cuadrada.

- El atajo del selector de HyDE (`Super + Shift + U`) está desactivado en `keybinds-user.lua`. **El selector sigue en el menú de HyDE de Waybar, en "Select Lockscreen": no usarlo.** Abre una pantalla de bloqueo real por cada opción recorrida, y puede terminar con la cuenta bloqueada por contraseñas fallidas.
- HyDE vuelve a copiar sus otros layouts en cada actualización. No molestan mientras no se elija otro.
- Si se pierde la selección, poner `HYPRLOCK_LAYOUT="rh-sf-pro"` en `~/.local/state/hyde/staterc` y correr `hyde-shell hyprlock --reload`.
- Tras 3 contraseñas fallidas, el sistema bloquea la cuenta 10 minutos, aunque después se escriba bien.

## Servicios al inicio

HyDE los inicia desde `hyde.config.start`:

| Nombre | Qué inicia |
|---|---|
| `bar` | Waybar |
| `wallpaper` | Wallpaper |
| `notifications` | Dunst |
| `idle_daemon` | hypridle |
| `blue_light_filter_daemon` | hyprsunset |
| `text_clipboard`, `image_clipboard`, `clipboard_persist` | Historial del portapapeles |
| `applet_network_manager`, `applet_bluetooth`, `applet_removable_media` | Íconos de red, Bluetooth y discos |
| `battery_notify` | Avisos de batería |
| `auth_dialogue` | Diálogo de contraseña de administrador |
| `hyde_config` | Vigila `config.toml` |
| `dbus_share_picker`, `systemd_share_picker`, `xdg_portal_reset` | Integración con el sistema. No tocar |

Propio: KDE Connect, en `hyprland.lua`.

**Notificaciones:** las maneja Dunst. SwayNC también está instalado; solo uno de los dos puede funcionar a la vez.

## Shell

`~/.zshenv` define `ZDOTDIR=~/.config/zsh`. No se usa `~/.zshrc`.

| Archivo | Para qué |
|---|---|
| `~/.config/zsh/user.zsh` | PATH, variables y herramientas. SDKMAN debe quedar al final |
| `~/.config/zsh/.zshrc` | Alias que deban ganar sobre los de los plugins |
| `~/.config/zsh/conf.d/hyde/` | Archivos de HyDE. No editar |
| `~/.config/starship/starship.toml` | Prompt |

Powerlevel10k no se usa mientras Starship esté instalado.

## Git y actualizaciones de HyDE

Repo: `git@github.com:rodrygo-c-garcia/hyprland-configs.git`, rama `master`. Es **público**: no guardar tokens ni datos privados.

Se versiona solo lo propio. HyDE declara qué hace con cada archivo en `Scripts/dots/*.toml` de su repo:

| Acción | Qué hace al actualizar | Archivos | ¿En git? |
|---|---|---|---|
| `preserve` | No lo toca si ya existe | `hyprland.lua`, `hypridle.conf`, `hyprsunset.conf` | Sí |
| (no lo conoce) | Nada | `keybinds-user.lua` y otros `.lua` propios | Sí |
| `sync` | Lo reemplaza | `shaders/`, `hyprlock/`, `~/.local/share/hypr/` | No |
| Generado | Cambia con el tema o el layout | `hyprlock.conf`, `hyprlock/theme.conf`, `themes/colors.conf` | No |

El `.gitignore` ignora todo y habilita archivo por archivo. Los `.lua` nuevos entran solos.

Para un layout de bloqueo o un shader propio, copiar el original con el prefijo `rh-` (`hyprlock/rh-mio.conf`, `shaders/rh-mio.frag`). No editar el de HyDE. Los shaders necesitan `git add -f shaders/rh-mio.frag`, porque HyDE ignora toda esa carpeta.

### Guardar un cambio

```bash
cd ~/.config/hypr
hyprctl reload && hyprctl configerrors
git add -A && git commit -m "feat: descripción del cambio"
git push
```

### Actualizar HyDE

1. Commitear lo pendiente, para que `git status` quede limpio.
2. Traer la versión nueva y aplicarla **sin temas**:

   ```bash
   cd ~/Descargas/HyDE
   git pull
   cd Scripts
   ./install.sh -r -m
   ```

   `-r` actualiza la configuración. `-m` evita que vuelvan los temas borrados: **sin `-m`, HyDE los descarga todos otra vez**.
3. Comprobar que todo siga bien:

   ```bash
   cd ~/.config/hypr
   git status                                # lo normal es que no haya cambios
   hyprctl reload && hyprctl configerrors    # sin errores = OK
   ```

4. Si algún archivo propio cambió, revisarlo con `git diff`. Para volver a la versión propia: `git restore <archivo>`.
5. Ver si HyDE corrigió algo en los archivos que no toca (`preserve`), porque esas correcciones no llegan solas:

   ```bash
   diff ~/.config/hypr/hypridle.conf ~/Descargas/HyDE/Configs/.config/hypr/hypridle.conf
   ```

6. Cerrar sesión y volver a entrar, para reiniciar los servicios.

### Actualizar los temas

Los temas que se conservan están en `mis-temas.lst`. Para descargar su última versión:

```bash
~/Descargas/HyDE/Scripts/restore_thm.sh ~/.config/hypr/mis-temas.lst
```

- **Agregar un tema:** copiar su línea desde `~/Descargas/HyDE/Scripts/themepatcher.lst` y correr el comando anterior.
- **Quitar un tema:** elegir otro si está en uso, borrar su línea y eliminar sus carpetas en `~/.config/hyde/themes/`, `~/.themes/` y `~/.local/share/themes/`.
- No comentar líneas con `#`: el script las lee igual. Tampoco dejar líneas vacías.

### Imagen y frase al abrir la terminal

La muestra **fastfetch**, no kitty. Al abrir la terminal, `~/.config/zsh/user.zsh` ejecuta `fastfetch`, que elige al azar una imagen de `~/.config/hypr/logos/`.

- **Agregar o quitar imágenes:** copiarlas o borrarlas en esa carpeta. Conviene PNG con fondo transparente, de unos 600 px.
- **Usar siempre la misma:** dejar una sola.
- **Cambiar el tamaño:** `height`, en `~/.config/fastfetch/config.jsonc`.

La frase sale al azar de `~/.config/hypr/frases.txt`, una por línea. Formato: `"frase" — Autor`. Conviene que no pasen de 80 caracteres. HyDE usaba `hyprctl splash`, las frases propias de Hyprland, que cambian en Navidad y Año Nuevo.

HyDE marca `~/.config/fastfetch` como `preserve`, así que no pisa ese archivo. Si se instala en otra máquina, o si vuelven las imágenes de HyDE, estas dos líneas de `config.jsonc` deben quedar así:

```json
"source": "\"$(find $HOME/.config/hypr/logos -type f | shuf -n 1)\"",
"text": "grep . $HOME/.config/hypr/frases.txt | shuf -n 1"
```

### Orden de las apps en rofi

rofi ordena las apps por cantidad de aperturas y guarda la cuenta en `~/.cache/rofi3.druncache`. Solo suma lo que se abre desde rofi, y nunca descuenta. Para que el orden siga el uso actual, `rh-rofi-decay` reduce todos los puntos a la mitad una vez por semana. Si la PC estaba apagada, corre al volver a entrar.

HyDE no conoce estos archivos, así que no los toca al actualizar. Para instalarlos, o después de editarlos en `rofi-adaptativo/`:

```bash
cd ~/.config/hypr/rofi-adaptativo
install -Dm755 -t ~/.local/bin/ rh-rofi-decay
install -Dm644 -t ~/.config/systemd/user/ rh-rofi-decay.service rh-rofi-decay.timer
systemctl --user daemon-reload
systemctl --user enable --now rh-rofi-decay.timer
```

- **Aplicarlo ahora:** `rh-rofi-decay`.
- **Ver cuándo corre:** `systemctl --user list-timers rh-rofi-decay.timer`.
- **Cambiar la frecuencia:** `OnCalendar` en el timer (`daily`, `weekly`, `monthly`).
- **Desactivarlo:** `systemctl --user disable --now rh-rofi-decay.timer`.

### Asistente de voz y texto

`rh-asistente` es el asistente del escritorio, y **Pixel** es su robot: el nombre con el que se presenta y al que se le puede hablar ("Pixel, subí el volumen"). Los archivos y los comandos se siguen llamando `rh-asistente` y `rh-asistente-robot`.

Recibe un pedido hablado o escrito ("bajá el brillo", "abrí Firefox y poné YouTube"), le pregunta a Gemini qué acciones corresponden y las ejecuta. Solo puede hacer lo que está en una lista: brillo, volumen, abrir una app, una web o un archivo, cerrar una app y suspender. Necesita internet.

HyDE no conoce estos archivos, así que no los toca al actualizar.

**Instalarlo**, o después de editar algo en `asistente/`:

1. Guardar la clave de Gemini en `~/.config/rh-asistente/clave`, en una sola línea, y protegerla con `chmod 600 ~/.config/rh-asistente/clave`. Si otros usuarios pueden leerla, el servicio no arranca.
2. Correr `~/.config/hypr/asistente/instalar.sh`. Si ya hay una lista de acciones instalada, la conserva; con `--forzar` la reemplaza por la del repo. Hace falta cuando la del repo trae algo nuevo, como los porcentajes de brillo y volumen. Al final comprueba que el servicio quedó en marcha; si no, termina con error y dice cómo ver el motivo.

**Por voz:** mantener `Super + Espacio`, hablar y soltar.

- El micrófono está abierto solo mientras se mantiene la tecla. Si se mantiene más de 30 segundos, corta solo y envía lo grabado.
- Un toque de menos de 0,3 segundos se ignora.
- [Pixel](#pixel-el-robot-en-pantalla) muestra lo que entendió y lo que hizo. Si no está en marcha, lo muestra una notificación. La cuenta regresiva de suspender se avisa siempre, también si la orden fue escrita, con cómo cancelarla.
- Apretar la tecla durante la cuenta regresiva de suspender no la cancela. Para eso están el botón **Cancelar** del robot y `rh-asistente cancelar`.
- Con la sesión bloqueada o la PC suspendida, la tecla no puede abrir el micrófono. Si la sesión se bloquea mientras se la mantiene, soltarla lo cierra igual y envía lo grabado.
- Para apagar las notificaciones: `systemctl --user edit rh-asistente`, agregar `Environment=RH_ASISTENTE_AVISOS=0` debajo de `[Service]` y reiniciar el servicio.

**Por texto:** con Pixel (`Super + Shift + Espacio`) o desde una terminal:

```bash
rh-asistente pedir "bajá el brillo"
rh-asistente pedir --simular "suspendete"   # muestra lo que haría, sin hacerlo
rh-asistente pedir --audio orden.wav        # un clip WAV ya grabado, de hasta 30 segundos
rh-asistente cancelar                       # cancela la orden en curso
rh-asistente estado
rh-asistente eventos                        # cambios de estado, un JSON por línea
```

- Suspender espera 5 segundos. Se cancela con `rh-asistente cancelar` o con `Ctrl + C` en la terminal donde se pidió. Cerrar esa terminal **no** cancela: la PC se suspende igual. Para eso está `rh-asistente cancelar`, desde cualquier otra.
- Si hay varios archivos o apps con ese nombre, no abre ninguno y los muestra. Repetir la orden con el nombre completo.
- La búsqueda de archivos dura hasta 4 segundos y no entra en carpetas ocultas, `node_modules` ni otros discos (tampoco en subvolúmenes de btrfs). Si no llegó a mirar todo, no abre nada y muestra lo que encontró. Para abrirlo, repetir la orden con la ruta, por ejemplo `~/Documentos/factura.pdf`.
- **Brillo y volumen:** con un porcentaje quedan en ese nivel ("subí el brillo al 60%", "bajá el volumen al 30%"). Sin porcentaje se mueven un paso: 10% el brillo, 5% el volumen.
- El brillo no baja del 5%, para no dejar la pantalla a oscuras. Si se pide menos, queda en el 5% y lo dice. El volumen no pasa del 100%: pedir más se rechaza.
- Un porcentaje es siempre el nivel final. Para "subí el volumen un 10%" se mueve un paso. Si el nivel pedido va en contra de la orden, como subir a menos de lo que hay, no hace nada y lo dice.
- La respuesta dice el nivel que quedó de verdad, leído después del cambio: `Brillo al 5 %, el mínimo permitido (pediste 2 %)`.
- **Cerrar una app:** "cerrá Firefox", "cerrá todas las ventanas de Brave", "cerrá Firefox y Brave". Cierra todas las ventanas de esa app, en todos los espacios de trabajo, también en los especiales.
  - Es como apretar el botón de cerrar de cada ventana: si hay algo sin guardar, la app puede preguntar. Espera hasta 3 segundos, mira cuáles siguen abiertas y lo dice. Todo el cierre dura unos 10 segundos como mucho. Nunca termina un programa a la fuerza.
  - Busca por el nombre de la app. Si es una app instalada que no tiene ventanas abiertas, lo dice y no cierra nada. Si no es ninguna app, busca por el título de las ventanas. En ese caso cierra solo las que tienen ese título: "cerrá YouTube" cierra la ventana del navegador que lo está mostrando, con todas sus pestañas, y deja las otras.
  - Si coinciden varias apps, no cierra ninguna y las muestra. Si son más de 12 ventanas, tampoco.
  - Si algo falla a mitad de camino, dice cuántas llegó a cerrar.
  - "Cerrá todo" no hace nada, a propósito. Tampoco sirve un nombre de una sola letra.
- El robot y las notificaciones muestran una frase corta, y debajo el detalle técnico si la orden falló, se rechazó o era simulada. La terminal agrega el detalle técnico entre corchetes.
- Si el sistema rechaza una acción, por ejemplo suspender mientras algo lo impide, figura como fallida con el motivo.
- `pedir` termina con código 0 solo si se hizo todo. Si no entendió, si hay que elegir o si se canceló, termina con 1.

#### Pixel, el robot en pantalla

Pixel muestra en qué anda el asistente y deja escribirle. Es el programa `rh-asistente-robot`. Mide 56 × 60 píxeles. En reposo no está en pantalla, así que no tapa nada. Aparece abajo a la derecha, en el monitor que tiene el foco y sobre las ventanas, sin moverlas. `instalar.sh` lo instala junto con el asistente.

Aparece:

- mientras se mantiene `Super + Espacio` y hasta que termina esa orden;
- con `Super + Shift + Espacio`, listo para escribir;
- con cualquier orden en curso, cuenta regresiva o error, también los de la terminal.

Se va unos 4 segundos después de terminar. Un error queda 12 segundos, o hasta cerrarlo. Si el mouse está encima o el cursor está en el cuadro de texto, espera.

Al lado del robot, una burbuja dice siempre qué pasa: el estado, lo principal y, más chico, lo que se pidió o el detalle técnico. Si el texto es largo, se recorre adentro de la burbuja. Los dos ocupan solo lo que se ve, así que los clics de al lado llegan a las ventanas.

| Cara | La burbuja dice | Qué pasa |
|---|---|---|
| Ojos abiertos | Pixel: ¿en qué te ayudo? | Se lo llamó con el atajo y no hay ninguna orden en curso |
| Ondas | Te escucho | El micrófono está abierto |
| Tres puntos | Pensando, Entendido, Ejecutando | Está atendiendo la orden |
| Ceja levantada, en ámbar | Cuenta regresiva | Cuántos segundos faltan. Se puede cancelar |
| Sonrisa | Listo | Hizo todo |
| Ojos en cruz, en rojo | Hubo un problema | No hizo algo, y dice el motivo |
| Ojos en cruz, en rojo | Sin conexión | El servicio `rh-asistente` no está en marcha. Pixel sigue intentando solo. En reposo se ve al llamarlo |

- **Escribir una orden:** `Super + Shift + Espacio`, escribir y `Enter`. El mismo atajo lo esconde; si el cuadro de texto estaba a la vista pero sin el cursor, primero pone el cursor. Un clic en el robot también lo llama o lo esconde.
- **Cancelar:** durante la cuenta regresiva, el botón **Cancelar**. `Esc` hace lo mismo si la burbuja tiene el teclado.
- **Esconderlo:** `Esc` o el atajo. En un error, también **Descartar**. Con una orden en curso no se esconde: solo se va el cuadro de texto.
- **Al hablar** aparece sin quitarle el teclado a la ventana en uso. Pasarle el mouse por encima tampoco se lo quita. Para usar `Esc` ahí, primero apretar `Super + Shift + Espacio`; el botón "Cancelar" funciona siempre con un clic.
- **Tenerlo siempre a la vista:** `systemctl --user edit rh-asistente-robot`, agregar debajo de `[Service]` una línea `ExecStart=` vacía y otra `ExecStart=%h/.local/bin/rh-asistente-robot --siempre-visible`, y reiniciarlo.
- **Pantalla completa:** el robot se esconde detrás de la ventana y su atajo no hace nada. Mientras está tapado vuelven las notificaciones, también la de la cuenta regresiva, que dice cómo cancelarla.
- **Notificaciones:** mientras el robot está en marcha, el asistente no manda, porque el robot aparece solo. Si se lo para o queda tapado, vuelven.
- **Colores:** salen del fondo de pantalla, de `~/.cache/hyde/wall.dcol`, y cambian con él. Si no se puede leer o el texto quedaría poco legible, usa los del diseño original. El ámbar y el rojo no siguen al fondo.
- **Movimiento:** se apaga con `gsettings set org.gnome.desktop.interface enable-animations false`, que vale para todas las apps GTK.
- **Verlo sin dar órdenes:** `rh-asistente-robot --demo listo` muestra un estado de ejemplo. `--help` lista los demás. `Ctrl + C` lo cierra.

**Pararlo** hasta el próximo inicio de sesión: `systemctl --user stop rh-asistente-robot`. **Desactivarlo:** `systemctl --user disable --now rh-asistente-robot`. El asistente sigue funcionando por voz y por terminal, con notificaciones.

#### Acciones y seguridad

**Agregar una acción.** Editar `~/.config/rh-asistente/acciones.toml` y copiar el cambio a `asistente/acciones.toml`, para que quede en el repo. Los tipos de argumento están explicados al principio del archivo. Ejemplo:

```toml
[bloquear]
descripcion = "Bloquea la pantalla."
nivel = "directo"
comando = ["loginctl", "lock-session"]
frase = "Bloqueé la pantalla"
```

`frase` es lo que se muestra al terminar bien, y es opcional. Puede llevar los argumentos de la acción entre llaves, como `"Abrí {nombre}"`.

Después, `systemctl --user restart rh-asistente` y probar con `--simular`. Si la lista tiene un error, el servicio no arranca y dice cuál es en `journalctl --user -u rh-asistente`.

**Reglas de seguridad:**

- Solo corre lo que está en la lista, y revisa cada argumento antes. Lo demás se rechaza y se informa.
- El asistente no usa un shell para correr los comandos: no sirven `|`, `>`, `&&` ni variables.
- El servicio no arranca si un comando de la lista nombra `sudo`, `sudo-rs`, `sudoedit`, `pkexec`, `doas`, `su`, `su-rs` o `run0`, ni si usa como argumento, o como primera palabra de uno, `sh`, `bash`, `rbash`, `dash`, `zsh`, `fish`, `ksh`, `csh`, `tcsh` o `busybox`. Tampoco con `kill`, `pkill`, `killall` o `xkill`, que terminan programas a la fuerza, ni con `hyprctl`, salvo el comando exacto de `cerrar_app`. Esto protege de errores al escribir la lista, no de alguien que la edite a propósito.
- Con los argumentos ya puestos, vuelve a mirar cada parte del comando y su primera palabra. Si es uno de esos programas, rechaza la acción. El detalle está al principio de `acciones.toml`.
- No abre apps cuya línea `Exec` nombre uno de los programas de administrador.
- Solo abre archivos que están de verdad en la carpeta personal: un enlace a algo de afuera no cuenta.
- No puede saber qué hace por dentro un programa o un script. Antes de agregar uno a la lista, revisarlo.
- Las acciones con `nivel = "confirmar"` esperan 5 segundos antes de correr.
- Sin red, si Gemini tarda más de 10 segundos o si da un error, avisa y no hace nada.

**Dónde queda cada cosa:**

- **Clave:** `~/.config/rh-asistente/clave`. Nunca va al repo, que es público, ni aparece en los mensajes o el historial.
- **Historial:** `~/.local/state/rh-asistente/historial.jsonl`. Guarda cada pedido, lo que se hizo y cuánto tardó. Al pasar 1 MB queda la mitad más nueva. Se puede borrar.
- **Audio:** la grabación va a `$XDG_RUNTIME_DIR`, que está en memoria, y se borra antes de enviarla. En el historial queda solo el texto que entendió Gemini.
- **Lo que sale de la PC:** el audio o el texto del pedido, solo al pedir algo, y la descripción de las acciones, que van a Gemini. La búsqueda de apps y archivos se hace acá.

**Desactivar todo:** `systemctl --user disable --now rh-asistente rh-asistente-robot`.

## Problemas comunes

**Un cambio no se aplica.** Correr `hyprctl reload && hyprctl configerrors`. Si no hay errores, revisar si hay un workflow activo: existe `~/.local/state/hyde/lua_state/workflows.lua`.

**Un atajo ejecuta dos cosas.** Los flags no coinciden con los de HyDE. Ver [Reemplazar un atajo de HyDE](#reemplazar-un-atajo-de-hyde).

**La sesión arranca vacía.** Revisar que el bloque `if not hyde then` siga al principio de `hyprland.lua`.

**El botón Logout no hace nada.** HyDE cree que la sesión la maneja `uwsm` y corre `uwsm stop`, que no cierra nada. Lo corrige `~/.config/hyde/scripts/uwsm`, una carpeta que HyDE no toca al actualizar. Si falta, copiarlo desde `hyde-scripts/uwsm`.

**Probar un archivo sin aplicarlo:**

```bash
Hyprland --verify-config -c /ruta/al/archivo.lua
```

## Atajos

`Super + /` muestra la lista completa y actualizada.

### Propios

| Atajo | Acción |
|---|---|
| `Super + Enter` | Pantalla completa (también con el Enter numérico) |
| `Super + Shift + D` | Menú de logout |
| `Super + Espacio` (mantener) | Hablarle a Pixel, el asistente |
| `Super + Shift + Espacio` | Escribirle a Pixel |
| `Super + KP_Add / KP_Multiply / KP_Subtract` | Temperatura de color |

### Apps y menús

| Atajo | Acción |
|---|---|
| `Super + T / E / B / C` | Terminal / archivos / navegador / editor |
| `Super + Alt + T` | Terminal desplegable |
| `Super + A` | Buscar aplicaciones |
| `Super + Tab` | Buscar ventanas abiertas |
| `Super + Shift + E` | Buscar archivos |
| `Super + V` | Portapapeles |
| `Super + ,` / `Super + .` | Emojis / símbolos |
| `Super + Shift + K` | Calculadora |
| `Super + Shift + /` | Buscar en la web |
| `Ctrl + Shift + Esc` | Monitor del sistema |

### Ventanas

| Atajo | Acción |
|---|---|
| `Super + Q` | Cerrar |
| `Super + W` | Alternar flotante |
| `Super + J` | Cambiar la dirección de la división |
| `Super + G` | Agrupar |
| `Super + Shift + F` | Fijar en todos los workspaces |
| `Super + flechas` | Mover el foco |
| `Super + Shift + flechas` | Redimensionar |
| `Super + Ctrl + Shift + flechas` | Mover la ventana |
| `Super + clic izquierdo / derecho` | Arrastrar / redimensionar |

### Workspaces

| Atajo | Acción |
|---|---|
| `Super + 1..0` | Ir al workspace 1 a 10 |
| `Super + teclado numérico` | Ir al workspace 11 a 20 |
| `Super + Shift + número` | Mover la ventana y seguirla |
| `Super + Alt + 1..0` | Mover la ventana sin seguirla |
| `Super + Ctrl + ← / →` | Workspace anterior / siguiente |
| `Super + S` | Mostrar el scratchpad |
| `Super + Shift + S` | Mandar la ventana al scratchpad |

### Sistema

| Atajo | Acción |
|---|---|
| `Super + L` | Bloquear |
| `Ctrl + Alt + Supr` | Menú de logout |
| `Super + K` | Cambiar el layout del teclado |
| `Super + P` | Capturar una zona |
| `Super + Alt + P` / `Impr Pant` | Capturar el monitor / todos |
| `Super + Ctrl + S` | Leer texto de la pantalla (OCR) |
| `Super + Shift + P` | Selector de color |
| `Super + Alt + G` | Modo juego |
| `Super + Ctrl + B` | Ocultar Waybar |
