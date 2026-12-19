#!/usr/bin/env bash
set -euo pipefail

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user disable --now ring-remote.service >/dev/null 2>&1 || true
fi

rm -f "$HOME/.config/systemd/user/ring-remote.service"
rm -f "$HOME/.local/share/applications/io.github.ringremote.RingRemote.desktop"
rm -f "$HOME/.local/bin/ring-remote"
rm -rf "$HOME/.local/share/ring-remote"

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload >/dev/null 2>&1 || true
fi

echo "==> Удалено. Конфиг сохранён в ~/.config/ring-remote/ (удалите вручную при необходимости)."
