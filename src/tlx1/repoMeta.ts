export interface PlatformInfo {
  id: 'linux' | 'windows' | 'android';
  folder: string;
  title: string;
  artifact: string;
  stack: string;
  summary: string;
  installCmd: string;
  files: string[];
  capabilities: string[];
}

export const PLATFORMS: PlatformInfo[] = [
  {
    id: 'linux',
    folder: 'linux/',
    title: 'Linux (Desktop & Hyprland)',
    artifact: 'tl-x1-ring-remote_1.0.0_all.deb · .tar.gz',
    stack: 'Python 3.11+ · evdev / uinput · GTK4 + libadwaita',
    summary: 'Фоновый демон ringd перехватывает HID-интерфейсы TL-X1 и эмулирует клавиатуру/мышь с HI_RES-скроллом. Работает в Hyprland + Caelestia, GNOME, KDE, Sway и X11.',
    installCmd: 'sudo apt install ./tl-x1-ring-remote_1.0.0_all.deb\nsudo usermod -aG input "$USER"\nsystemctl --user enable --now ring-remote.service',
    files: [
      'linux/config.py',
      'linux/ringd.py',
      'linux/gui.py',
      'linux/ring-remote',
      'linux/install.sh',
      'linux/uninstall.sh',
      'linux/build-deb.sh',
      'linux/packaging/99-ring-remote.rules',
      'linux/packaging/ring-remote.service',
      'linux/packaging/io.github.ringremote.RingRemote.desktop',
      'linux/requirements.txt',
      'linux/README.md',
    ],
    capabilities: [
      'Исправлен баг потери команд exec: в ActionPicker._store()',
      'Безопасная блокировка lock-файла (режим a+ вместо w)',
      'Сброс зажатых клавиш-модификаторов при остановке демона',
      'Диагностика ringd --check и инверсия осей touch_invert_x/y',
    ],
  },
  {
    id: 'windows',
    folder: 'windows/',
    title: 'Windows 10 / 11',
    artifact: 'TL-X1-RingRemote-Windows.exe',
    stack: 'Python 3.12 · Win32 SendInput · WH_KEYBOARD_LL · PyInstaller',
    summary: 'Портативный исполняемый файл без установки. Перехватывает кнопки TL-X1 без прав администратора, работает в системном трее и поддерживает автозапуск Windows.',
    installCmd: 'cd windows\n.\\build-exe.ps1',
    files: [
      'windows/config.py',
      'windows/win_input.py',
      'windows/service.py',
      'windows/gui.py',
      'windows/main.py',
      'windows/requirements.txt',
      'windows/build-exe.ps1',
      'windows/README.md',
    ],
    capabilities: [
      'Низкоуровневый WH_KEYBOARD_LL хук с защитой от рекурсии',
      'Ввод Unicode-текста, сочетаний клавиш, кликов и колеса мыши',
      'Автопоиск подключённых HID-интерфейсов TL-X1',
      'Импорт и экспорт общего config.toml из Linux и Android',
    ],
  },
  {
    id: 'android',
    folder: 'android/',
    title: 'Android 8.0+',
    artifact: 'TL-X1-RingRemote-Android.apk',
    stack: 'Kotlin · Jetpack Compose · Material 3 · AccessibilityService',
    summary: 'Нативное приложение с системной службой перехвата кнопок TL-X1, жестами свайпа/скролла (dispatchGesture), управлением медиа, громкостью и навигацией.',
    installCmd: 'cd android\ngradle assembleDebug',
    files: [
      'android/settings.gradle.kts',
      'android/build.gradle.kts',
      'android/app/build.gradle.kts',
      'android/app/src/main/AndroidManifest.xml',
      'android/app/src/main/java/.../MainActivity.kt',
      'android/app/src/main/java/.../model/RingConfig.kt',
      'android/app/src/main/java/.../data/ConfigRepository.kt',
      'android/app/src/main/java/.../service/RingAccessibilityService.kt',
      'android/app/src/main/java/.../service/BluetoothMonitor.kt',
      'android/app/src/main/java/.../ui/RingRemoteScreen.kt',
      'android/README.md',
    ],
    capabilities: [
      'Перехват клавиш через onKeyEvent() в AccessibilityService',
      'Свайпы и скролл ленты/видео через GestureDescription',
      'Мониторинг сопряжённого TL-X1 (Android 12+ BLUETOOTH_CONNECT)',
      'Импорт/экспорт config.toml через системный проводник Android',
    ],
  },
];

export const WORKFLOWS = [
  {
    file: '.github/workflows/build-all.yml',
    title: 'Полная сборка и релиз',
    triggers: 'push (main/master), теги v*, ручной запуск',
    outputs: 'tl-x1-ring-remote-linux · windows-exe · android-apk · GitHub Release',
    description: 'Параллельно проверяет синтаксис, тестирует config.toml, собирает .deb/.tar.gz, .exe и .apk, считает SHA-256 и при публикации тега v* автоматически прикрепляет файлы к релизу.',
  },
  {
    file: '.github/workflows/build-linux.yml',
    title: 'Сборка Linux (.deb + .tar.gz)',
    triggers: 'изменения в linux/** или ручной запуск',
    outputs: 'tl-x1-ring-remote_1.0.0_all.deb · .tar.gz',
    description: 'Запускает py_compile, упаковывает Debian-пакет с udev-правилами и systemd-юнитом и создаёт портативный архив.',
  },
  {
    file: '.github/workflows/build-windows.yml',
    title: 'Сборка Windows (.exe)',
    triggers: 'изменения в windows/** или ручной запуск',
    outputs: 'TL-X1-RingRemote-Windows.exe',
    description: 'Собирает автономный windowed исполняемый файл на раннере windows-latest с помощью PyInstaller.',
  },
  {
    file: '.github/workflows/build-android.yml',
    title: 'Сборка Android (.apk)',
    triggers: 'изменения в android/** или ручной запуск',
    outputs: 'TL-X1-RingRemote-Android.apk',
    description: 'Компилирует проект Kotlin + Jetpack Compose с JDK 17 и Gradle 8.9 в готовый к установке APK.',
  },
];

export const AUDIT_FIXES = [
  {
    scope: 'linux/gui.py',
    issue: 'Пользовательские команды exec: тихо сбрасывались в "none"',
    fix: 'В ActionPicker._store() добавлен тип "command" (в config.py пресет exec использует kind="command").',
  },
  {
    scope: 'linux/ringd.py',
    issue: 'Повторный запуск демона перезаписывал PID в lock-файле',
    fix: 'Открытие LOCK_PATH переведено на режим "a+" с усечением файла только после успешного flock().',
  },
  {
    scope: 'linux/ringd.py',
    issue: 'Модификаторы могли оставаться зажатыми при SIGTERM',
    fix: 'Добавлен гарантированный сброс очереди pending_releases в методе shutdown().',
  },
  {
    scope: 'linux/config.py',
    issue: 'Инверсия свайпов была захардкожена в ringd.py',
    fix: 'Параметры touch_invert_x и touch_invert_y вынесены в config.toml и в интерфейс Настроек.',
  },
  {
    scope: 'linux/ringd.py',
    issue: 'Жёсткая привязка к Hyprland / Caelestia / wpctl',
    fix: 'Добавлены fallback на pactl, ydotool/xdotool, Alt+Tab, Alt+F4, F11 и диагностика --check.',
  },
  {
    scope: 'linux/config.py',
    issue: 'Сбой чтения config.toml с UTF-8 BOM из Windows',
    fix: 'Перед разбором TOML удаляется маркер BOM на всех трёх платформах.',
  },
];

export const GIT_COMMANDS = `git init
git add .
git commit -m "TL-X1 Ring Remote: Linux, Windows, Android + GitHub Actions"
git branch -M main
git remote add origin https://github.com/<ваш-аккаунт>/tl-x1-ring-remote.git
git push -u origin main

# Автоматическая сборка и публикация релиза с .deb, .exe и .apk:
git tag v1.0.0
git push origin v1.0.0`;
