# hyprland-configs

Mi configuración personal de Hyprland sobre [HyDE](https://github.com/HyDE-Project/HyDE).

Este repo guarda solo lo propio. La base (temas, barra, menús, scripts) la instala HyDE.

| Archivo | Contenido |
|---|---|
| `hyprland.lua` | Monitores, input, apariencia, reglas y autostart |
| `keybinds-user.lua` | Atajos propios |
| `hypridle.conf` | Tiempos de inactividad |
| `hyprsunset.conf` | Temperatura de color |
| `mis-temas.lst` | Temas de HyDE que uso |
| `logos/` | Imágenes de la terminal (fastfetch) |
| `frases.txt` | Frases de la terminal (fastfetch) |
| `DOCUMENTACION.md` | Guía completa y recetas |

## Instalar en otra máquina

1. Instalar HyDE e iniciar sesión una vez.
2. Traer esta configuración:

   ```bash
   cd ~/.config/hypr
   git init -b master
   git remote add origin git@github.com:rodrygo-c-garcia/hyprland-configs.git
   git fetch origin
   git checkout -f -B master origin/master   # pisa los archivos versionados
   ```

3. Revisar los monitores en `hyprland.lua` y aplicar:

   ```bash
   hyprctl reload && hyprctl configerrors
   ```

La configuración de 2024, anterior a HyDE, sigue en el historial de git.
