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

## Публикация и скачивание готовых файлов (2 репозитория)

Для защиты исходного кода используется схема из двух репозиториев:
1. **Этот репозиторий (Private)** — хранит исходный код, тесты и GitHub Actions сборку.
2. **Публичный репозиторий релизов ([`Maksim426/TL-X1-ring-remote-release`](https://github.com/Maksim426/TL-X1-ring-remote-release))** — содержит только готовые файлы для скачивания (`.exe`, `.deb`, `.sh`, `.tar.gz`, `.apk`) и контрольные суммы SHA-256.

### Как включить автопубликацию релизов и сайта
1. В публичном репозитории `https://github.com/Maksim426/TL-X1-ring-remote-release` включите **GitHub Pages**: `Settings → Pages → Build and deployment → Source: Deploy from a branch → main / (root)`. (Сайт автоматически откроется по адресу `https://maksim426.github.io/TL-X1-ring-remote-release/`.)
2. Переведите основной репозиторий с исходным кодом в **Private** (`Settings → General → Danger Zone → Change repository visibility`).
3. Выпустите Fine-grained Personal Access Token в GitHub (`Settings → Developer settings → Personal access tokens → Fine-grained tokens`) с доступом **только к `TL-X1-ring-remote-release`** и правом **`Contents: Read and write`**.
4. Добавьте этот токен в **приватный** репозиторий: `Settings → Secrets and variables → Actions → New repository secret` с именем **`RELEASE_REPO_TOKEN`**.
5. При каждом `push` в `main`/`master`:
   - `build-all.yml` собирает `.exe`, `.sh`, `.deb`, `.tar.gz`, `.apk` и SHA-256, публикует релиз **и обновляет `index.html`, `README.md`, `LICENSE` в `TL-X1-ring-remote-release`** (исходный код туда не попадает);
   - `sync-release-site.yml` отдельно обновляет только страницу сайта за ~10 секунд при изменении файлов в `release-repo/`.
   - Если предпочитаете деплой через GitHub Actions вместо ветки `main / (root)`, добавьте файл `release-repo/.github/workflows/deploy-pages.yml` во второй репозиторий и выберите `Source: GitHub Actions`.

### Что скачивать пользователям
- **Linux**: `tl-x1-ring-remote-<версия>-linux-installer.sh` (универсальный установщик), `tl-x1-ring-remote_<версия>_all.deb` (Debian/Ubuntu) или `*.tar.gz`
- **Windows**: `TL-X1-RingRemote-Setup-Windows.exe` (установщик) или `TL-X1-RingRemote-Windows.exe` (портативный)
- **Android**: `TL-X1-RingRemote-Android.apk`
- Задать конкретную версию вручную можно через тег:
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
