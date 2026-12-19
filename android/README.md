# Кольцо-пульт TL-X1 — Android

Нативное приложение на **Kotlin + Jetpack Compose (Material 3)** для управления **миниатюрным Bluetooth-пультом TL-X1** на Android 8.0+.

## Возможности

- **Перехват клавиш через `AccessibilityService`** (`RingAccessibilityService`): громкость, медиа, свайпы/скролл (`dispatchGesture`), Back/Home/Recents/Notifications/Lock Screen.
- **Переключение режимов** долгим удержанием назначенной кнопки.
- **Мониторинг сопряжённого `TL-X1`** через Bluetooth API (с поддержкой `BLUETOOTH_CONNECT` для Android 12+).
- **Общий формат `config.toml`** с импортом/экспортом через системный проводник Android (совместим с Linux и Windows).

## Установка готового APK

1. Скачайте `TL-X1-RingRemote-Android.apk` из раздела **Releases** или **Actions** на GitHub.
2. Разрешите установку из этого источника и установите APK.
3. Подключите пульт **TL-X1** в настройках Bluetooth.
4. Откройте «TL-X1 Пульт» → нажмите **«Включить службу»** → включите «Управление миниатюрным пультом TL-X1» в Специальных возможностях.

## Сборка локально

```bash
cd android
gradle assembleDebug
```

Готовый APK: `android/app/build/outputs/apk/debug/app-debug.apk`.
