# Кольцо-пульт TL-X1 — Linux

Нативный фоновый демон (`ringd.py`) и монохромный графический редактор (`gui.py`, GTK4 + libadwaita) для **миниатюрного Bluetooth-пульта TL-X1**.

## Что исправлено и улучшено

- **Исправлено сохранение пользовательских команд (`exec:`)**: в `ActionPicker._store()` исправлена проверка типа поля (`"command"`).
- **Безопасная блокировка `ringd`**: повторный запуск демона больше не затирает PID активного процесса.
- **Корректное завершение**: при остановке демона гарантированно отпускаются все зажатые виртуальные клавиши.
- **Инверсия осей сенсора**: настройки `touch_invert_x` и `touch_invert_y` вынесены в `config.toml` и в интерфейс Настроек.
- **Универсальные fallback**: кроме Hyprland + Caelestia работают `pactl` (громкость), `ydotool`/`xdotool` (текст), `Alt+Tab` / `Alt+F4` / `F11` (окна).
- **Диагностика**: команда `python3 ringd.py --check` и кнопка «Диагностика» в Настройках.
- **Совместимость с Windows/Android**: автоматическое удаление UTF-8 BOM при чтении `config.toml`.

## Быстрая установка

### Из исходников (Arch, Fedora, Debian, Ubuntu)

```bash
chmod +x install.sh
./install.sh --with-udev
```

### Из `.deb` пакета (Debian / Ubuntu)

```bash
sudo apt install ./tl-x1-ring-remote_1.0.0_all.deb
sudo usermod -aG input "$USER"
systemctl --user enable --now ring-remote.service
```

## Запуск и проверка

- Графический редактор: `ring-remote` (или «Кольцо-пульт TL-X1» в меню приложений)
- Диагностика: `ringd --check` или `python3 ~/.local/share/ring-remote/ringd.py --check`
- Логи демона: `journalctl --user -u ring-remote.service -f`
- Конфиг: `~/.config/ring-remote/config.toml` (общий формат для Linux, Windows и Android)
