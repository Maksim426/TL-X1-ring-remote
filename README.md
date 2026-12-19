# Пульт TL-X1 — Управление 7-кнопочным Bluetooth-пультом

Кроссплатформенный комплекс для **единственной поддерживаемой модели** — кнопочного Bluetooth-пульта **TL-X1** (ровно 7 физических кнопок, без сенсорной поверхности и жестов):

- **крестовина**: `▲` (вверх), `◄` (влево), `♡` (центр), `►` (вправо), `▼` (вниз)
- **нижний ряд**: `⏻` (питание, слева), камера (справа)

## Структура репозитория

| Папка | Платформа | Формат сборки | Описание |
|---|---|---|---|
| [`linux/`](linux/) | Linux (Hyprland + Caelestia, GNOME, KDE, Sway, X11) | `*-linux-installer.sh`, `.deb`, `.tar.gz` | Демон `ringd.py` (`evdev`/`uinput`) + монохромный GUI `gui.py` (GTK4 + libadwaita) |
| [`windows/`](windows/) | Windows 10 / 11 | `TL-X1-RingRemote-Setup-Windows.exe`, `TL-X1-RingRemote-Windows.exe` | Установщик (Inno Setup) + портативный `.exe`, перехват `WH_KEYBOARD_LL`, `SendInput`, трей, автозапуск |
| [`android/`](android/) | Android 8.0+ | `TL-X1-RingRemote-Android.apk` | Kotlin + Jetpack Compose + `AccessibilityService` (медиа, громкость, навигация, прокрутка экрана по кнопке) |
| [`tests/`](tests/) | Автотесты | `python3 -B tests/test_tlx1.py` | Модульные тесты на моках (парсинг действий, миграция конфига, автомат 7 кнопок) |
| [`.github/workflows/`](.github/workflows/) | GitHub Actions CI/CD | Автосборка | Автоматическая сборка установщиков/пакетов `.sh`, `.deb`, `.exe`, `.apk` + публикация Releases |

## Общий конфиг `config.toml`

Все три приложения используют единый формат конфигурации **`config.toml`**:
- **Linux**: `~/.config/ring-remote/config.toml`
- **Windows**: `%APPDATA%\ring-remote\config.toml`
- **Android**: импорт / экспорт через системный проводник

Устаревшие поля старых версий (если они остались в старом файле) мягко игнорируются при чтении и не попадают в новый `config.toml` при сохранении.

Поддерживаются множественные режимы (Медиа, Стрелки, Окна, Команды, Игра и пользовательские), переключение режимов долгим удержанием назначенной кнопки, обучение коду кнопки с пульта и простая строка для собственной терминальной команды (`exec:...`).

## Скачивание готовых файлов (GitHub Actions / Releases)

1. Откройте вкладку **Releases** (при каждом `push` в `main`/`master` автоматически выпускается свежий релиз `v1.0.<номер>`).
2. Скачайте нужный файл:
   - **Linux**: `tl-x1-ring-remote-<версия>-linux-installer.sh` (универсальный установщик) или `tl-x1-ring-remote_<версия>_all.deb` (Debian/Ubuntu)
   - **Windows**: `TL-X1-RingRemote-Setup-Windows.exe` (установщик) или `TL-X1-RingRemote-Windows.exe` (портативный)
   - **Android**: `TL-X1-RingRemote-Android.apk`
3. При необходимости вы можете задать конкретную версию вручную через тег:
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```

## Локальные проверки

```bash
python3 -B tests/test_tlx1.py
python3 linux/ringd.py --check
python3 linux/ringd.py --monitor
python windows/main.py --check
```

## Лицензия

MIT License — см. [`LICENSE`](LICENSE).
