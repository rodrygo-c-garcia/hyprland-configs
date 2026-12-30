# AGENTS.md — Config de Hyprland de Rodrigo

Personalización sobre **HyDE**: HyDE aporta la base (temas, barra, menús, atajos, servicios) y acá se guardan solo las diferencias.

- **Stack**: Hyprland 0.57 + HyDE (config en **Lua**) + Zsh + Starship + AMD
- **Guía completa**: `DOCUMENTACION.md`
- **Neovim, tmux y `rh-dev`**: `TERMINAL.md`
- **Pixel, el asistente de voz**: tiene repo propio, `https://github.com/rodrygo-c-garcia/hypr-pixel`. Acá van solo sus tres atajos, en `keybinds-user.lua`
- **Qué cambió, por qué y qué aplicar en cada PC**: `CAMBIOS.md`

> La config es Lua. Los `.conf` antiguos de Hyprland (`hyprland.conf`, `userprefs.conf`, `keybindings.conf`, `windowrules.conf`, `monitors.conf`, `hyde.conf`, `init-services.conf`, `workspaces.conf`) ya no se cargan. No crearlos ni sugerirlos.

## Orden de carga

```
~/.config/hypr/hyprland.lua               entrada de Hyprland (propio)
  └─ ~/.local/share/hypr/hyde.lua         HyDE: variables, defaults, reglas, atajos, tema, autostart
       ├─ ~/.config/hypr/hyprland.lua     overrides propios: ganan sobre HyDE y el tema
       │    └─ require("keybinds-user")
       └─ lua_state/workflows.lua         si existe, se aplica al final y gana sobre lo propio
```

No borrar el bloque `if not hyde then ... end` de `hyprland.lua`: es el que carga HyDE.

## Qué se puede editar

| Ruta | Uso |
|---|---|
| ✅ `hyprland.lua` | Monitores, input, apariencia, reglas de ventana, autostart, apps por defecto |
| ✅ `keybinds-user.lua` | Atajos propios |
| ✅ `hypridle.conf` | Tiempos de inactividad |
| ✅ `hyprsunset.conf` | Perfiles horarios de temperatura de color (hoy sin valores activos) |
| ✅ `mis-temas.lst` | Temas que se conservan. Sin comentarios ni líneas vacías |
| ✅ `logos/` | Imágenes que muestra fastfetch al abrir la terminal |
| ✅ `frases.txt` | Frases que muestra fastfetch, una por línea |
| ✅ `hyde-scripts/` | Copia versionada de `~/.config/hyde/scripts/`, los scripts que ganan sobre los de HyDE |
| ✅ `rofi-adaptativo/` | Copia versionada de `~/.local/bin/rh-rofi-decay` y su timer de systemd (`~/.config/systemd/user/`) |
| ✅ `mic-laptop/` | Filtro de PipeWire que limpia el micrófono interno de la HP 255 G9. Se instala en `~/.config/pipewire/filter-chain.conf.d/` |
| ✅ `mic-usb/` | Filtro de PipeWire que quita eco de parlantes y ruido al micrófono de la cámara USB. Se instala en la misma carpeta |
| ✅ `~/.config/pypr/config.toml` | Terminal desplegable |
| ✅ `~/.config/hyde/config.toml` | Overrides de HyDE (hoy vacío) |
| 🟡 `hyprlock/` | Layouts de bloqueo. Cada update los reemplaza; los propios llevan prefijo `rh-` |
| 🟡 `shaders/` | Shaders de HyDE. Cada update los reemplaza; los propios llevan prefijo `rh-` |
| ❌ `hyprlock.conf` | Lo regenera HyDE al elegir layout |
| ❌ `themes/colors.conf` | Lo regenera wallbash; lo usa hyprlock |
| ❌ `~/.local/share/hypr/`, `~/.local/share/hyde/`, `~/.local/lib/hyde/`, `~/.local/bin/hyde-shell` | Código de HyDE. Cada update lo sobrescribe; usar solo como referencia |
| ❌ `~/.local/state/hyde/` | Estado generado (tema, colores) |

`.atl/`, `.engram`, `.pi/` y `odd/` son de los agentes de código, no de Hyprland.

## Convenciones

- Descripción de los atajos propios: `[Personalizado] ...`, para distinguirlos en `Super + /`.
- Para reemplazar un atajo de HyDE, copiar también sus flags desde `~/.local/share/hypr/lua/key_binds.lua`. Si no coinciden, quedan activos los dos.
- Si `hyprland.lua` crece, separar en otro archivo y cargarlo con `require("nombre")`. No usar nombres que ya usa HyDE (`variables`, `defaults`, `env`, `events`, `key_binds`, `window_rules`, `layer_rules`, `dynamic`, `start_up`).
- Scripts propios: `~/.local/bin/rh-*`.
- No inventar sintaxis Lua: buscar un ejemplo real en `~/.local/share/hypr/lua/`.

## Verificar un cambio

```bash
hyprctl reload && hyprctl configerrors   # sin errores = OK
```

El autostart (`hl.on("hyprland.start", ...)`) solo corre al iniciar sesión, no con `reload`.

## Git

- Repo público `rodrygo-c-garcia/hyprland-configs`, rama `master`. Conventional commits. Nunca commitear secretos.
- `.gitignore` funciona como lista de permitidos: se versiona solo lo propio. No agregar archivos que HyDE marca `sync` o que genera.
- Layouts de `hyprlock/` y `shaders/` propios: prefijo `rh-`.
- **Después de un `git pull` o de clonar:** leer `CAMBIOS.md` y correr su comprobación. Lo que va fuera de esta carpeta no se instala solo.
- **Al cambiar algo:** agregar su entrada en `CAMBIOS.md`, en el mismo commit.

## Actualizar HyDE

Siempre con `./install.sh -r -m`. Sin `-m` vuelven los temas borrados. Pasos completos en `DOCUMENTACION.md`.

## Hardware

- **GPU**: AMD Barcelo integrada (`amdgpu`). No hay NVIDIA.
- **eDP-1** (notebook): 1920x1080@60, posición `1920x0`, configurado en `hyprland.lua`.
- **HDMI-A-1** (externo): 1920x1080@74.97, posición `3840x0`, configurado en `hyprland.lua`. Tiene los workspaces 2, 3 y 4; la notebook, el 1 y el 5.

## Shell

`~/.zshenv` define `ZDOTDIR=~/.config/zsh`; no se usa `~/.zshrc`.

- `~/.config/zsh/user.zsh`: PATH, herramientas y variables. SDKMAN debe quedar al final.
- `~/.config/zsh/.zshrc`: alias que deban ganar sobre los de los plugins.
- `~/.config/starship/starship.toml`: prompt. Powerlevel10k no se usa mientras Starship esté instalado.
