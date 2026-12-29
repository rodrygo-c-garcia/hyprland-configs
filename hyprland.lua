-- Hyprland loads this file when it is started without a config, and it prefers
-- it over hyprland.conf. HyDE loads it too, last, as the override layer below.
-- The block keeps the two apart: hyde.lua sets `hyde` on its first line, so it
-- runs only when this file is the entry point and HyDE has not been loaded.
-- Removing it leaves a session with a cursor and nothing else.
if not hyde then
	local share = os.getenv("XDG_DATA_HOME") or (os.getenv("HOME") .. "/.local/share")
	local entry = share .. "/hypr/hyde.lua"
	local handle = io.open(entry, "r")
	if not handle then
		error("HyDE is not installed at " .. entry .. ". Run install.sh -r, or point Hyprland at your own config.")
	end
	handle:close()
	dofile(entry)
	-- HyDE has already loaded this file as the override layer. Stop here so the
	-- settings below do not run twice (duplicated gestures and autostart).
	return
end

-- Your Hyprland configuration. HyDE never overwrites this file.
--
-- It loads after HyDE's own binds, so settings here take precedence. Replacing
-- a bind needs more than that: see below. HyDE's defaults live in
-- ~/.local/share/hypr/lua/ and are overwritten on every update, so edits there
-- do not survive.
--
-- Adding a keybind:
--
--     hl.bind("SUPER + SPACE", hl.dsp.exec_cmd(hyde.sh.gamelauncher()), {
--         description = "[Utilities] game launcher",
--     })
--
-- Replacing one of HyDE's: bind the same combination again and yours takes
-- over, but copy its flags across as well. A bind counts as the same one only
-- when its flags match, and `description` is not a flag — miss one and both
-- binds stay live on that combination. Copy the whole options table from
-- ~/.local/share/hypr/lua/key_binds.lua and change only what you need:
--
--     hl.bind("F9", hl.dsp.exec_cmd(hyde.sh.volumecontrol("-o", "m")), {
--         locked = true,
--         description = "[Hardware Controls|Audio] un/mute output",
--     })
--
-- Press SUPER + / to see what is actually loaded, your own binds included.
-- The full reference is KEYBINDINGS.md in the HyDE repository.
--
-- Other Lua files next to this one can be pulled in with require("name").

-- Restored from the pre-update defaults.lua backup (2026-11-02). Keep personal
-- settings here: everything under ~/.local/share/hypr/lua/ is overwritten on
-- every update.

-- See https://wiki.hypr.land/Configuring/Monitors/
hl.monitor({ output = "eDP-1", mode = "1920x1080@60", position = "1920x0", scale = 1 })
hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@74.97", position = "3840x0", scale = 1 })

-- Workspaces por monitor. Sin el externo, Hyprland los pasa todos a la notebook.
for ws, output in pairs({ ["1"] = "eDP-1", ["2"] = "HDMI-A-1", ["3"] = "HDMI-A-1", ["4"] = "HDMI-A-1", ["5"] = "eDP-1" }) do
	hl.workspace_rule({ workspace = ws, monitor = output })
end

hl.config({
	input = {
		kb_options = "scrolllock:mod3",
		kb_layout = "us,es",
	},
	general = {
		snap = {
			border_overlap = true,
			monitor_gap = 1,
			window_gap = 1,
		},
	},
})

-- 3 dedos en horizontal: cambiar de workspace
hl.gesture({
	fingers = 3,
	direction = "horizontal",
	action = "workspace",
})

-- 4 dedos en cualquier dirección: mover el foco entre ventanas
for _, dir in ipairs({ "up", "down", "left", "right" }) do
	hl.gesture({
		fingers = 4,
		direction = dir,
		action = function()
			hl.dispatch(hl.dsp.focus({ direction = dir }))
		end,
	})
end

hl.on("hyprland.start", function()
	hl.exec_cmd("/usr/bin/kdeconnect-indicator")
end)

-- Personal keybinds live in their own file to keep this one small.
require("keybinds-user")
