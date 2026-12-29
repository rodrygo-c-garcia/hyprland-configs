# Replicar esta configuración en otra PC

Guía para un agente de código, o para seguirla a mano. La otra PC ya tiene Hyprland + HyDE.

**Reglas:** hacer una copia antes de pisar nada, mandar a la papelera en lugar de borrar, no vaciar la papelera y no suspender ni bloquear la sesión sin avisar.

## 1. Comprobar que sea compatible

- `~/.local/share/hypr/hyde.lua` debe existir. Si no existe, HyDE todavía usa `.conf`: actualizarlo primero y no seguir.
- Anotar monitores (`hyprctl monitors`), GPU (`lspci | grep -i vga`), tema activo (`HYDE_THEME` en `~/.local/state/hyde/staterc`) y dónde está el clon de HyDE. Acá es `~/Descargas/HyDE`.

## 2. Copia de seguridad

```bash
B=~/hypr-backup-$(date +%F-%H%M%S)
mkdir "$B" && cp -a ~/.config/hypr ~/.config/fastfetch "$B"/ && ls "$B"
```

## 3. Traer el repo

**Este paso pisa archivos.** Si `~/.config/hypr` ya es un repo de git, parar y preguntar: el primer comando lo comprueba y corta la cadena.

Hyprland recarga solo al cambiar `hyprland.lua`, así que los monitores pueden moverse hasta completar el paso 4.

```bash
cd ~/.config/hypr &&
  test ! -e .git &&
  git init -b master &&
  git remote add origin https://github.com/rodrygo-c-garcia/hyprland-configs.git &&
  git fetch origin &&
  git checkout -f -B master origin/master
```

Para subir cambios desde esta PC hace falta una clave SSH en GitHub y cambiar la dirección: `git remote set-url origin git@github.com:rodrygo-c-garcia/hyprland-configs.git`.

## 4. Adaptar lo que depende de la máquina

- **Monitores:** en `hyprland.lua`, las líneas `hl.monitor` y el bucle de `hl.workspace_rule` son de la notebook original. Cambiarlos por los datos de esta PC, o por los que tenía en la copia.
- **Ajustes propios de esta PC:** comparar la copia con lo nuevo (`hyprland.lua`, `keybinds-user.lua`, `hypridle.conf`) y preguntar qué conservar.
- **KDE Connect:** `hyprland.lua` lo inicia. Si no está instalado, quitar esa línea.
- **Sección Hardware de `AGENTS.md`:** describe la notebook original.

Estos cambios son solo de esta PC. Guardarlos en una rama propia, no en `master`:

```bash
git switch -c otra-pc
git add -A && git commit -m "chore: ajustes de esta PC"
```

Para traer después las novedades de la otra PC: `git fetch origin && git merge origin/master`. Después, seguir [`CAMBIOS.md`](CAMBIOS.md) para aplicar lo que va fuera del repo.

## 5. Lo que está fuera del repo

**Imagen y frases de la terminal.** En `~/.config/fastfetch/config.jsonc`, reemplazar el `source` de `logo` y el `text` del módulo que usa `hyprctl splash`:

```json
"source": "\"$(find $HOME/.config/hypr/logos -type f | shuf -n 1)\"",
"text": "grep . $HOME/.config/hypr/frases.txt | shuf -n 1"
```

**Pantalla de bloqueo.** En `~/.local/state/hyde/staterc`, dejar `HYPRLOCK_LAYOUT="rh-sf-pro"` (agregar la línea si falta) y regenerar:

```bash
hyde-shell hyprlock --reload
```

**Botón Logout.** Corrige un error de HyDE:

```bash
mkdir -p ~/.config/hyde/scripts
cp ~/.config/hypr/hyde-scripts/uwsm ~/.config/hyde/scripts/ && chmod +x ~/.config/hyde/scripts/uwsm
```

**Orden de rofi por uso reciente.** Instalar el script y su timer:

```bash
cd ~/.config/hypr/rofi-adaptativo
install -Dm755 -t ~/.local/bin/ rh-rofi-decay
install -Dm644 -t ~/.config/systemd/user/ rh-rofi-decay.service rh-rofi-decay.timer
systemctl --user daemon-reload && systemctl --user enable --now rh-rofi-decay.timer
```

**Asistente de voz y texto.** Necesita una clave propia de la API de Gemini, que no está en el repo. Crearla en [AI Studio](https://aistudio.google.com) y guardarla sin mostrarla en pantalla: pegarla cuando el comando quede esperando y apretar Enter.

```bash
mkdir -p ~/.config/rh-asistente && read -rs k && echo "$k" > ~/.config/rh-asistente/clave && chmod 600 ~/.config/rh-asistente/clave
~/.config/hypr/asistente/instalar.sh
rh-asistente pedir --simular "bajá el brillo"    # responde qué haría, sin hacerlo
```

Usa `pw-record`, `brightnessctl`, `wpctl`, `gio`, GTK4 y `gtk4-layer-shell`. Un agente de código no debe leer ni pedir la clave en el chat. Sin clave, el resto de la configuración funciona igual: para no usar el asistente, saltear este paso y quitar sus tres atajos de `keybinds-user.lua`.

**Inactividad.** Reiniciar el servicio para que tome `hypridle.conf`:

```bash
systemctl --user restart hyde-Hyprland-idle.service
```

## 6. Limpieza (opcional, preguntar antes)

- **Temas:** se conservan los de `mis-temas.lst`. De los demás, mandar a la papelera sus carpetas en `~/.config/hyde/themes/`, `~/.themes/` y `~/.local/share/themes/`. Antes, revisar que no tengan wallpapers propios y que ninguno sea el tema activo.
- **Íconos:** solo los que no use ningún tema conservado (`$ICON_THEME` en cada `hypr.theme`).
- **Layouts de bloqueo:** en `hyprlock/`, conservar `rh-*`, `HyDE.conf` y `theme.conf`.
- **Archivos viejos sin uso en `~/.config/hypr`:** `hyde.conf`, `init-services.conf`, `workspaces.conf`, `userprefs.conf`, `keybindings.conf`, `windowrules.conf`, `monitors.conf` y `pyprland.toml`. Antes, pasar a Lua lo que siga haciendo falta y copiar los ajustes de `pyprland.toml` a `~/.config/pypr/config.toml`, que es el que lee `pypr`.
- **No tocar:** `hypridle.conf`, `hyprlock.conf`, `hyprsunset.conf`, `shaders/` y `themes/`.

## 7. Verificar

```bash
hyprctl reload && hyprctl configerrors    # sin errores
git -C ~/.config/hypr status              # solo los cambios de esta PC
grep LAYOUT_PATH= ~/.config/hypr/hyprlock.conf   # rh-sf-pro.conf
```

A mano: abrir una terminal, probar los gestos de 3 y 4 dedos si hay touchpad, bloquear con `Super + L` y, con el modo café apagado, suspender y ver que pida la contraseña.

Desde ahora, actualizar HyDE con `./install.sh -r -m`. Sin `-m` vuelven los temas borrados.
