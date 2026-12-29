#!/usr/bin/env bash
# Instala el asistente y su robot fuera de esta carpeta y los deja andando como servicios.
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

install -Dm755 -t "$HOME/.local/bin/" "$origen/rh-asistente" "$origen/rh-asistente-robot"
install -Dm644 -t "$HOME/.config/systemd/user/" "$origen/rh-asistente.service" "$origen/rh-asistente-robot.service"

if [[ -e "$config/acciones.toml" && $forzar -eq 0 ]]; then
    cmp -s "$origen/acciones.toml" "$config/acciones.toml" ||
        echo "Se conserva $config/acciones.toml, que es distinta a la del repo. Para reemplazarla: instalar.sh --forzar"
else
    install -Dm644 -t "$config/" "$origen/acciones.toml"
fi

# El servicio no arranca si otros usuarios pueden leer la clave.
[[ ! -e "$config/clave" ]] || chmod 600 "$config/clave"
[[ -s "$config/clave" ]] || echo "Falta la clave de Gemini en $config/clave (ver DOCUMENTACION.md)." >&2

systemctl --user daemon-reload
systemctl --user enable rh-asistente.service rh-asistente-robot.service
# restart y no start: si ya estaba andando, toma la versión nueva.
systemctl --user restart rh-asistente.service

# restart no avisa si el servicio se cae enseguida: tiene que responder y seguir ahí un segundo después.
responde() { "$HOME/.local/bin/rh-asistente" estado >/dev/null 2>&1; }
for _ in {1..10}; do
    responde && break
    sleep 0.5
done
sleep 1
if ! responde; then
    echo "El servicio no quedó en marcha. Ver el motivo con: journalctl --user -u rh-asistente -n 20 --no-pager" >&2
    exit 1
fi

# El robot va después: si falla, las órdenes por voz y por terminal andan igual.
systemctl --user restart rh-asistente-robot.service
sleep 2
if ! systemctl --user is-active --quiet rh-asistente-robot.service; then
    echo "El asistente anda, pero el robot no. Ver el motivo con: journalctl --user -u rh-asistente-robot -n 20 --no-pager" >&2
    exit 1
fi
echo "Listo. Probar con: rh-asistente pedir --simular \"bajá el brillo\""
