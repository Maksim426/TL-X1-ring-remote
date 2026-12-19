# Пульт TL-X1 — Linux

Нативный фоновый демон (`ringd.py`) и монохромный графический редактор (`gui.py`, GTK4 + libadwaita) для **7-кнопочного Bluetooth-пульта TL-X1** (без сенсорной поверхности и жестов):

- крестовина: `▲` (вверх), `◄` (влево), `♡` (центр), `►` (вправо), `▼` (вниз)
- нижний ряд: `⏻` (питание, слева), камера (справа)

## Основные возможности и исправления

- **Только физические кнопки**: удалены все устаревшие секции сенсорной поверхности/жестов; старые `config.toml` с ними читаются с мягким игнорированием лишних полей.
- **Определение кода кнопки с пульта**: при необходимости любую из 7 кнопок можно привязать нажатием на физическом пульте (с отменой и таймаутом 10 с).
- **Безопасная работа с конфигом**: при повреждённом `config.toml` демон продолжает работу на предыдущей валидной конфигурации, а GUI создаёт бэкап `.corrupt-*.toml` перед сохранением.
- **Надёжный перехват**: исключение собственных виртуальных устройств `uinput`, сброс залипших клавиш по `SYN_DROPPED` / отключению / завершению, refcount удержаний, очередь IPC (`CMD_DIR`).
- **Своя команда `exec:`**: простая однострочная строка ввода терминальной команды с кнопкой «Тест».
- **Универсальные fallback**: кроме Hyprland + Caelestia работают `pactl` (громкость), `ydotool`/`xdotool` (текст), `Alt+Tab` / `Alt+F4` / `F11` (окна).
- **Диагностика и монитор**: `python3 ringd.py --check`, `python3 ringd.py --monitor` (печать сырых `EV_KEY`/`EV_ABS`/`EV_REL`) и кнопка «Диагностика» в Настройках.

## Быстрая установка

### Универсальный установщик `.sh` (Arch, Fedora, openSUSE, Debian, Ubuntu)

```bash
chmod +x tl-x1-ring-remote-*-linux-installer.sh
./tl-x1-ring-remote-*-linux-installer.sh
```

Удаление: `./tl-x1-ring-remote-*-linux-installer.sh --uninstall`

### Из исходников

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

- Графический редактор: `ring-remote` (или «Пульт TL-X1» в меню приложений)
- Диагностика: `ringd --check` или `python3 ~/.local/share/ring-remote/ringd.py --check`
- Сырые события: `ringd --monitor` или `python3 ~/.local/share/ring-remote/ringd.py --monitor`
- Логи демона: `journalctl --user -u ring-remote.service -f`
- Конфиг: `~/.config/ring-remote/config.toml` (общий формат для Linux, Windows и Android)
