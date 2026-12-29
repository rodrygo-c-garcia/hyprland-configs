#!/usr/bin/env bash
# Instala el asistente fuera de esta carpeta y lo deja andando como servicio.
# No pisa la lista de acciones ya instalada, salvo con --forzar.
set -euo pipefail

forzar=0
case "${1:-}" in
    "") ;;
    --forzar) forzar=1 ;;
    *) echo "Uso: instalar.sh [--forzar]" >&2; exit 2 ;;
esac

origen="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
config="$HOME/.config/rh-asistente"

install -Dm755 -t "$HOME/.local/bin/" "$origen/rh-asistente"
install -Dm644 -t "$HOME/.config/systemd/user/" "$origen/rh-asistente.service"

if [[ -e "$config/acciones.toml" && $forzar -eq 0 ]]; then
    cmp -s "$origen/acciones.toml" "$config/acciones.toml" ||
        echo "Se conserva $config/acciones.toml, que es distinta a la del repo. Para reemplazarla: instalar.sh --forzar"
else
    install -Dm644 -t "$config/" "$origen/acciones.toml"
fi

[[ -s "$config/clave" ]] || echo "Falta la clave de Gemini en $config/clave (ver DOCUMENTACION.md)."

systemctl --user daemon-reload
systemctl --user enable rh-asistente.service
# restart y no start: si ya estaba andando, toma la versión nueva.
systemctl --user restart rh-asistente.service
echo "Listo. Probar con: rh-asistente pedir --simular \"bajá el brillo\""
