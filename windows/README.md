# Кольцо-пульт TL-X1 — Windows

Нативное приложение для **Windows 10 / 11** для управления миниатюрным Bluetooth-пультом **TL-X1**.
Собирается в один портативный файл **`TL-X1-RingRemote-Windows.exe`** (через GitHub Actions или локально).

## Возможности

- Низкоуровневый перехват клавиш пульта (`WH_KEYBOARD_LL`) без прав администратора.
- Нативная эмуляция ввода через Win32 `SendInput`: клавиши, сочетания, Unicode-текст, клики, колёсико мыши, медиа и громкость.
- Работа в системном трее (`pystray`) и опциональный автозапуск с Windows.
- Обучение кнопке с пульта («Определить кнопку с пульта»).
- Полная совместимость по `config.toml` (`%APPDATA%\ring-remote\config.toml`) с Linux и Android.

## Запуск готового `.exe`

1. Скачайте `TL-X1-RingRemote-Windows.exe` из раздела **Releases** или **Actions** на GitHub.
2. Подключите пульт **TL-X1** по Bluetooth в параметрах Windows.
3. Запустите `.exe` (при закрытии окно сворачивается в трей).

## Сборка вручную (PowerShell)

```powershell
cd windows
.\build-exe.ps1
```

Готовый файл появится в `windows/dist/TL-X1-RingRemote-Windows.exe`.
