-- Personal keybinds, loaded from hyprland.lua with require("keybinds-user").
-- This file lives in ~/.config/hypr/, outside HyDE's managed tree, so updates
-- never overwrite it. It loads after HyDE's own binds, so same-combo binds here
-- take precedence (dedup is already enabled by key_binds.lua).

local MOD = hyde.config.modifiers.main
local _F

-- ===================== PERSONALIZADO =====================

-- # Brillo (temperatura de color via wl-gammarelay)
_F = {description = "[Personalizado|Brillo] temperatura de color neutral 6500K", locked = true}
hl.bind(MOD .. " + KP_Add", hl.dsp.exec_cmd("hyprctl hyprsunset temperature 6500"), _F)
_F = {description = "[Personalizado|Brillo] temperatura de color cálida 4200K", locked = true}
hl.bind(MOD .. " + KP_Multiply", hl.dsp.exec_cmd("hyprctl hyprsunset temperature 4200"), _F)
_F = {description = "[Personalizado|Brillo] temperatura de color cálida 2700K", locked = true}
hl.bind(MOD .. " + KP_Subtract", hl.dsp.exec_cmd("hyprctl hyprsunset temperature 2700"), _F)

-- Pantalla completa de un app
_F = {description = "[Window Management] toggle fullscreen en ventana enfocada"}
hl.bind(MOD .. " + Return", hl.dsp.window.fullscreen(), _F)
_F = {description = "[Window Management] toggle fullscreen (teclado numérico)"}
hl.bind(MOD .. " + KP_Enter", hl.dsp.window.fullscreen(), _F)

-- Lanza opcion de logout
_F = {description = "[Personalizado] lanzar opción de logout"}
hl.bind(MOD .. " + SHIFT + D", hl.dsp.exec_cmd(hyde.sh.session.logout.launcher()), _F)

-- Pixel, el asistente de voz (https://github.com/rodrygo-c-garcia/hypr-pixel). Sin él instalado, estos atajos no hacen nada.
-- El micrófono está abierto solo mientras se mantiene la tecla.
-- Solo soltar lleva "locked": con la sesión bloqueada no se puede abrir el micrófono,
-- pero si se bloquea mientras se habla, soltar la tecla igual lo cierra.
_F = {description = "[Personalizado] asistente de voz: mantener para hablar"}
hl.bind(MOD .. " + SPACE", hl.dsp.exec_cmd("rh-asistente grabar iniciar"), _F)
_F = {description = "[Personalizado] asistente de voz: soltar para enviar", release = true, locked = true}
hl.bind(MOD .. " + SPACE", hl.dsp.exec_cmd("rh-asistente grabar terminar"), _F)
_F = {description = "[Personalizado] asistente: abrir o cerrar el robot para escribirle"}
hl.bind(MOD .. " + SHIFT + SPACE", hl.dsp.exec_cmd("rh-asistente-robot --alternar"), _F)

-- Quita el atajo del selector de layouts de bloqueo de HyDE (sigue en el menú de Waybar): abre una pantalla de bloqueo
-- por cada opción recorrida y puede dejar la cuenta bloqueada por intentos fallidos.
hl.unbind(MOD .. " + SHIFT + U")
