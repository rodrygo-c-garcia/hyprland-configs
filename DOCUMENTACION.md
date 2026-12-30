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

### Micrófono interno de la notebook

El micrófono interno de la HP 255 G9 llega en dos canales, y el derecho es solo ruido saturado. Los programas mezclan los dos: por eso se oye como una fiesta o un tren. `mic-laptop/rh-mic-laptop.conf` crea otro micrófono, **"Micrófono laptop (sin ruido)"**, que usa nada más que el izquierdo. El original sigue en la lista: no elegirlo.

```bash
install -Dm644 -t ~/.config/pipewire/filter-chain.conf.d/ ~/.config/hypr/mic-laptop/rh-mic-laptop.conf
systemctl --user enable --now filter-chain.service
```

- **Cuándo se usa:** al desconectar el micrófono USB, y el USB vuelve solo al conectarlo. Si no pasa, elegir una vez este y después el USB: el sistema recuerda ese orden.
- **Usarlo siempre:** `pactl set-default-source rh-mic-laptop`. También se elige en `pavucontrol` o en cada app.
- **Volumen del micrófono en uso:** `pactl set-source-volume @DEFAULT_SOURCE@ 60%`, o en `pavucontrol`, pestaña Dispositivos de entrada.
- **Probarlo:** `pw-record --target rh-mic-laptop /tmp/prueba.wav`, hablar, `Ctrl + C` y `pw-play /tmp/prueba.wav`.
- **Quitarlo:** borrar el archivo de `filter-chain.conf.d/` y correr `systemctl --user disable --now filter-chain.service`.

### Micrófono de la cámara USB

`mic-usb/rh-mic-usb.conf` crea **"Micrófono USB (limpio)"**: le quita al micrófono de la cámara lo que suena por los parlantes, el ruido de fondo y los graves. El original sigue disponible.

```bash
install -Dm644 -t ~/.config/pipewire/filter-chain.conf.d/ ~/.config/hypr/mic-usb/rh-mic-usb.conf
systemctl --user enable filter-chain.service && systemctl --user restart filter-chain.service
```

- **Usarlo siempre:** `pactl set-default-source rh-mic-usb`. Sin la cámara conectada queda mudo: elegir otro.
- **Volver al original:** elegir "USB 2.0 Camera" en `pavucontrol`, pestaña Dispositivos de entrada.
- **No quita el rebote de la voz en las paredes.** Eso baja acercando el micrófono, o con cortinas, alfombra o ropa cerca.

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
| `Super + KP_Add / KP_Multiply / KP_Subtract` | Temperatura de color |
| `Super + Espacio` (mantener) | Hablarle a [Pixel](https://github.com/rodrygo-c-garcia/hypr-pixel), si está instalado |
| `Super + Shift + Espacio` | Escribirle a Pixel |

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
