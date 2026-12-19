# TL-X1 Ring Remote — Управление миниатюрным пультом TL-X1

Кроссплатформенный комплекс для полного управления миниатюрным Bluetooth-пультом **TL-X1** (крестовина ▲ ◄ ● ► ▼, кнопки питания/камеры и сенсорная поверхность со свайпами и скроллом).

## Структура репозитория

| Папка | Платформа | Формат сборки | Описание |
|---|---|---|---|
| [`linux/`](linux/) | Linux (Hyprland + Caelestia, GNOME, KDE, Sway, X11) | `.deb`, `.tar.gz` | Демон `ringd.py` (`evdev`/`uinput`) + монохромный GUI `gui.py` (GTK4 + libadwaita) |
| [`windows/`](windows/) | Windows 10 / 11 | `TL-X1-RingRemote-Windows.exe` | Перехват `WH_KEYBOARD_LL`, ввод Win32 `SendInput`, системный трей, автозапуск |
| [`android/`](android/) | Android 8.0+ | `TL-X1-RingRemote-Android.apk` | Kotlin + Jetpack Compose + `AccessibilityService` (жесты, медиа, громкость, навигация) |
| [`.github/workflows/`](.github/workflows/) | GitHub Actions CI/CD | Автосборка | Автоматическая сборка `.deb`, `.tar.gz`, `.exe` и `.apk` + публикация Releases по тегу `v*` |

## Общий конфиг `config.toml`

Все три приложения используют единый формат конфигурации **`config.toml`**:
- **Linux**: `~/.config/ring-remote/config.toml`
- **Windows**: `%APPDATA%\ring-remote\config.toml`
- **Android**: импорт / экспорт через системный проводник

Поддерживаются множественные режимы (Скролл, Стрелки, Окна, Команды, Игра и пользовательские), переключение режимов долгим удержанием кнопки, обучение кнопке с пульта, свайпы/тапы и инверсия осей сенсора.

## Скачивание готовых файлов (GitHub Actions / Releases)

1. Откройте вкладку **Releases** (или **Actions** → последний успешный запуск `Build & Release TL-X1 Ring Remote`).
2. Скачайте нужный файл:
   - **Linux**: `tl-x1-ring-remote_1.0.0_all.deb` или `tl-x1-ring-remote-1.0.0-linux.tar.gz`
   - **Windows**: `TL-X1-RingRemote-Windows.exe`
   - **Android**: `TL-X1-RingRemote-Android.apk`
3. Для выпуска нового релиза создайте тег:
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```

## Основные исправления в исходной Linux-версии

- Исправлена потеря пользовательских команд `exec:` при редактировании в GUI (`ActionPicker._store()` не учитывал тип `"command"`).
- Исправлена гонка при блокировке lock-файла `ringd` (используется `"a+"` вместо `"w"`).
- Добавлен гарантированный сброс зажатых виртуальных клавиш при завершении демона.
- Вынесены настройки инверсии осей сенсора (`touch_invert_x`, `touch_invert_y`) и добавлена диагностика `ringd --check`.
- Добавлены универсальные fallback-команды для окружений без Hyprland/Caelestia (`pactl`, `ydotool`, `xdotool`, `Alt+Tab`, `Alt+F4`).
- Добавлено автоматическое удаление UTF-8 BOM для совместимости с конфигами из Windows.

## Лицензия

MIT License — см. [`LICENSE`](LICENSE).
