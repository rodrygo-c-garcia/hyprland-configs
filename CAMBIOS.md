# Registro de cambios

Qué cambió, por qué y qué hay que hacer en cada PC. `git pull` trae los archivos de esta carpeta, pero **no instala lo que va fuera de ella**: eso se aplica a mano, una vez por PC.

## Para el agente de código

Si la PC todavía no tiene este repo, seguir [`OTRA-PC.md`](OTRA-PC.md) completo. Si ya lo tiene:

1. Con `git status` limpio, traer lo nuevo. En `master`: `git pull --ff-only`. En una rama propia de esa PC (`otra-pc`): `git fetch origin && git merge origin/master`. Si hay conflictos en `hyprland.lua`, conservar los monitores de esa PC.
2. Correr la [comprobación](#comprobar-qué-falta).
3. Por cada `FALTA`, leer su entrada, explicarle a la persona qué hace y aplicar el paso indicado.
4. Repetir la comprobación y correr `hyprctl reload && hyprctl configerrors`.

No hace falta anotar qué se aplicó: la comprobación mira el estado real de la PC.

## Comprobar qué falta

Solo lee, no cambia nada.

```bash
r=~/.config/hypr
ver() { if eval "$2" >/dev/null 2>&1; then echo "OK     $1"; else echo "FALTA  $1"; fi; }
ver rofi-adaptativo 'cmp $r/rofi-adaptativo/rh-rofi-decay ~/.local/bin/rh-rofi-decay &&
  cmp $r/rofi-adaptativo/rh-rofi-decay.service ~/.config/systemd/user/rh-rofi-decay.service &&
  cmp $r/rofi-adaptativo/rh-rofi-decay.timer ~/.config/systemd/user/rh-rofi-decay.timer &&
  systemctl --user is-active rh-rofi-decay.timer'
ver asistente 'cmp $r/asistente/rh-asistente ~/.local/bin/rh-asistente &&
  test -s ~/.config/rh-asistente/clave && test -s ~/.config/rh-asistente/acciones.toml &&
  systemctl --user is-active rh-asistente.service &&
  cmp $r/asistente/rh-asistente-robot ~/.local/bin/rh-asistente-robot &&
  systemctl --user is-active rh-asistente-robot.service'
ver boton-logout 'cmp $r/hyde-scripts/uwsm ~/.config/hyde/scripts/uwsm && test -x ~/.config/hyde/scripts/uwsm'
ver pantalla-de-bloqueo 'grep "LAYOUT_PATH=.*rh-sf-pro" $r/hyprlock.conf'
ver terminal-logos-frases 'grep hypr/logos ~/.config/fastfetch/config.jsonc && grep hypr/frases.txt ~/.config/fastfetch/config.jsonc'
```

## Cambios

Lo más nuevo va arriba.

### 2026-12-29 · `asistente`: órdenes por voz y por texto con IA

- **Por qué:** pedirle acciones a la compu con palabras ("bajá el brillo", "abrí Firefox y poné YouTube") en lugar de buscar el atajo o el menú.
- **Qué hace:** se mantiene `Super + Espacio`, se habla y se suelta; también se puede escribir con `rh-asistente pedir "..."`. El servicio `rh-asistente` le manda la orden a Gemini, que elige acciones de una lista propia (`acciones.toml`). Solo corre lo que está en esa lista, sin `sudo`. Suspender espera 5 segundos y se puede cancelar.
- **Con HyDE:** no modifica nada suyo. Son archivos `rh-*` que su instalador no conoce.
- **Cerrar apps:** "cerrá Firefox" cierra todas sus ventanas en todos los workspaces, como si se apretara su botón de cerrar. Nunca mata procesos.
- **Robot:** se llama Pixel y mide 56 × 60 px, con un globo de texto a su izquierda. En reposo no está en pantalla, para no tapar nada. Aparece abajo a la derecha mientras se habla, al apretar `Super + Shift + Espacio` para escribirle y mientras corre una orden; se va solo unos segundos después. Muestra con la cara y un texto qué está haciendo, y toma los colores del wallpaper.
- **Privacidad:** el micrófono se abre solo mientras se mantiene la tecla. El audio va a Google en ese momento y se borra de la PC.
- **Aplicar:** guardar una clave de la API de Gemini en `~/.config/rh-asistente/clave` (no está en el repo) y correr `~/.config/hypr/asistente/instalar.sh`.
- **Más detalle:** "Asistente de voz y texto", en `DOCUMENTACION.md`.

### 2026-12-29 · Monitor externo a 75 Hz y workspaces fijos

- **Por qué:** sin configurar, Hyprland usaba el externo a 60 Hz aunque soporta 74.97, y los workspaces no tenían un monitor asignado.
- **Qué hace:** en `hyprland.lua`, fija el modo de `HDMI-A-1`, deja los workspaces 1 y 5 en la notebook y los 2, 3 y 4 en el externo.
- **Aplicar:** **no copiarlo tal cual en otra PC.** Depende de sus monitores: ver `hyprctl monitors` y el paso 4 de `OTRA-PC.md`.

### 2026-12-29 · `rofi-adaptativo`: rofi ordena las apps por uso reciente

- **Por qué:** rofi ordena por cantidad de aperturas, pero nunca descuenta. Una app de uso diario quedaba detrás de otras que se usaron mucho antes, y fuera de las 6 que muestra el menú.
- **Qué hace:** un timer de systemd corre `rh-rofi-decay` una vez por semana y reduce todos los puntos a la mitad.
- **Con HyDE:** no modifica nada suyo. Son archivos `rh-*` que su instalador no conoce.
- **Aplicar:** "Orden de rofi por uso reciente", en el paso 5 de `OTRA-PC.md`.
- **Opcional:** si esa PC ya acumuló puntajes de cientos, correr `rh-rofi-decay` dos o tres veces para que el orden se adapte antes. Los puntos son de cada PC y no se versionan.
- **Más detalle:** "Orden de las apps en rofi", en `DOCUMENTACION.md`.

### 2026-12-28 · `boton-logout`: el botón Logout cierra la sesión

- **Por qué:** HyDE cree que toda sesión gráfica la maneja `uwsm` y corre `uwsm stop`, que no cierra nada si la sesión se inició de otra forma.
- **Qué hace:** un `uwsm` propio, en una carpeta que HyDE no toca, responde bien a esa consulta y pasa el resto al programa real.
- **Aplicar:** "Botón Logout", en el paso 5 de `OTRA-PC.md`.

### 2026-12-25 · Guías de Neovim, tmux y Java

- **Qué es:** solo documentación (`TERMINAL.md`, `TUTORIAL.md`).
- **Aplicar:** nada. La configuración que describen (`~/.config/nvim`, `~/.config/tmux`, `~/.local/bin/rh-dev`) **no está en este repo**: `git pull` no la instala.

### 2026-12-25 · `pantalla-de-bloqueo`: layout propio con Tux

- **Por qué:** cada actualización de HyDE reemplaza sus layouts. El propio lleva prefijo `rh-` y se conserva.
- **Aplicar:** "Pantalla de bloqueo", en el paso 5 de `OTRA-PC.md`.

### 2026-12-25 · `terminal-logos-frases`: imagen y frase propias al abrir la terminal

- **Por qué:** mostrar logos de Linux y frases en español en lugar de los que trae HyDE.
- **Aplicar:** "Imagen y frases de la terminal", en el paso 5 de `OTRA-PC.md`.

### 2026-12-25 · Base en Lua sobre HyDE

- **Por qué:** HyDE pasó su configuración a Lua y los `.conf` de 2024 ya no se cargan.
- **Incluye:** gestos del touchpad, pantallas que se apagan por inactividad, bloqueo antes de suspender y lista de temas propia.
- **Aplicar:** `OTRA-PC.md` completo.

## Agregar una entrada

Todo cambio de comportamiento se anota acá, en el mismo commit: fecha, nombre corto, **por qué**, qué hace y cómo aplicarlo. Si instala algo fuera de esta carpeta, además:

1. guardar una copia en el repo y habilitarla en `.gitignore`;
2. escribir los comandos en el paso 5 de `OTRA-PC.md`;
3. sumar una línea `ver` a la comprobación.
