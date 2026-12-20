package io.github.ringremote.tlx1.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Context
import android.content.Intent
import android.graphics.Path
import android.media.AudioManager
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.KeyEvent
import android.view.accessibility.AccessibilityEvent
import android.widget.Toast
import io.github.ringremote.tlx1.data.ConfigRepository
import io.github.ringremote.tlx1.model.RingMode

class RingAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: RingAccessibilityService? = null
            private set

        fun testAction(raw: String): Boolean {
            val svc = instance ?: return false
            svc.performAction(raw)
            return true
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private val holdRunnables = mutableMapOf<String, Runnable>()
    private val holdFired = mutableSetOf<String>()
    private val lastDownAt = mutableMapOf<String, Long>()
    private var audioManager: AudioManager? = null
    private val debounceMs = 35L

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        val cfg = ConfigRepository.ensureLoaded(this)
        if (cfg.settings.backgroundService) {
            RingForegroundService.sync(this)
        }
        RingForegroundService.refreshNotification(this)
        ConfigRepository.postEvent("Служба TL-X1 активна")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Реагируем на аппаратные клавиши пульта в onKeyEvent
    }

    private fun clearHoldTimers() {
        holdRunnables.values.forEach { handler.removeCallbacks(it) }
        holdRunnables.clear()
        holdFired.clear()
        lastDownAt.clear()
    }

    override fun onInterrupt() {
        clearHoldTimers()
    }

    override fun onUnbind(intent: Intent?): Boolean {
        if (instance === this) instance = null
        clearHoldTimers()
        RingForegroundService.refreshNotification(this)
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        clearHoldTimers()
        RingForegroundService.refreshNotification(this)
        super.onDestroy()
    }

    override fun onKeyEvent(event: KeyEvent): Boolean {
        val cfg = ConfigRepository.ensureLoaded(this)
        val keyName = androidKeyToRingKey(event.keyCode, event.scanCode) ?: return false

        // Защита от повторного перехвата программно инжектированных событий без физического устройства
        if (event.device == null && event.deviceId < 0) return false

        val devName = event.device?.name ?: "unknown"
        val isTlx1Device = BluetoothMonitor.isTlx1DeviceName(event.device?.name)
        val isExternalDevice = event.device != null && !event.device!!.isVirtual &&
            (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q || event.device!!.isExternal)

        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
            val nowMs = SystemClock.uptimeMillis()
            val prevMs = lastDownAt[keyName] ?: 0L
            if (nowMs - prevMs in 1 until debounceMs) {
                return true
            }
            lastDownAt[keyName] = nowMs
            ConfigRepository.recordSignal("$devName: kc=${event.keyCode} sc=${event.scanCode} -> $keyName")
        }

        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0 && ConfigRepository.isLearning()) {
            if (isTlx1Device || isExternalDevice || keyName !in setOf("KEY_VOLUMEUP", "KEY_VOLUMEDOWN", "KEY_POWER")) {
                if (ConfigRepository.consumeLearning(keyName)) {
                    return true
                }
            } else {
                ConfigRepository.postEvent("Пропущено ($devName не распознан как внешний): $keyName")
            }
        }

        val modeBtn = cfg.settings.modeButton
        val mapped = cfg.keymap.values.contains(keyName) || keyName == modeBtn
        if (!mapped) return false
        if (!isTlx1Device && !isExternalDevice && keyName in setOf("KEY_VOLUMEUP", "KEY_VOLUMEDOWN", "KEY_POWER")) {
            return false
        }

        val mode = activeMode(cfg.modes, ConfigRepository.activeModeId.value) ?: return false
        val action = mode.buttons[keyName] ?: "none"

        if (event.action == KeyEvent.ACTION_DOWN) {
            if (event.repeatCount > 0) {
                // Поглощаем автоповтор, чтобы KEY_NEXTSONG не утекал в плеер во время удержания
                return keyName == modeBtn || action != "none"
            }
            ConfigRepository.postEvent("Кнопка $keyName")
            if (keyName == modeBtn) {
                holdFired.remove(keyName)
                val r = Runnable {
                    holdFired.add(keyName)
                    val nextName = ConfigRepository.stepMode(this, 1)
                    RingForegroundService.refreshNotification(this)
                    if (cfg.settings.notify && nextName.isNotBlank()) {
                        Toast.makeText(this, "TL-X1: $nextName", Toast.LENGTH_SHORT).show()
                    }
                }
                holdRunnables[keyName] = r
                handler.postDelayed(r, cfg.settings.holdMs.toLong().coerceIn(250L, 3000L))
                return true
            }
            if (action != "none") {
                performAction(action)
                return true
            }
        } else if (event.action == KeyEvent.ACTION_UP) {
            holdRunnables.remove(keyName)?.let { handler.removeCallbacks(it) }
            if (keyName == modeBtn) {
                val wasHold = holdFired.remove(keyName)
                if (!wasHold && action != "none") {
                    performAction(action)
                }
                return true
            }
            if (action != "none") return true
        }

        return false
    }

    private fun activeMode(modes: List<RingMode>, activeId: String): RingMode? =
        modes.firstOrNull { it.id == activeId } ?: modes.firstOrNull()

    private fun performAction(raw: String) {
        val a = raw.trim()
        if (a.isEmpty() || a == "none") return
        val head = a.substringBefore(':')
        val rest = if (a.contains(':')) a.substringAfter(':') else ""

        when (head) {
            "volume_up" -> audioManager?.adjustVolume(AudioManager.ADJUST_RAISE, AudioManager.FLAG_SHOW_UI)
            "volume_down" -> audioManager?.adjustVolume(AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI)
            "volume_mute" -> audioManager?.adjustVolume(AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI)
            "media_play_pause" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)
            "media_next" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_NEXT)
            "media_prev" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_PREVIOUS)
            "media_stop" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_STOP)
            "scroll" -> {
                val dir = rest.substringBefore(':')
                val inv = ConfigRepository.configFlow.value.settings.scrollInvert
                val actualDir = if (inv) when (dir) {
                    "up" -> "down"
                    "down" -> "up"
                    "left" -> "right"
                    "right" -> "left"
                    else -> dir
                } else dir
                dispatchScreenScroll(actualDir)
            }
            "click" -> dispatchCenterPress()
            "url" -> {
                if (rest.isNotBlank()) {
                    val uri = Uri.parse(if (rest.contains("://")) rest else "https://$rest")
                    startActivity(Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                }
            }
            "app" -> {
                if (rest.isNotBlank()) {
                    packageManager.getLaunchIntentForPackage(rest)?.let {
                        startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                    }
                }
            }
            "key" -> when (rest.trim().uppercase()) {
                "KEY_BACK", "KEY_ESC" -> performGlobalAction(GLOBAL_ACTION_BACK)
                "KEY_HOMEPAGE", "KEY_HOME" -> performGlobalAction(GLOBAL_ACTION_HOME)
                "KEY_ENTER", "KEY_DPAD_CENTER" -> dispatchCenterPress()
                "KEY_MENU" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
                "KEY_VOLUMEUP" -> audioManager?.adjustVolume(AudioManager.ADJUST_RAISE, AudioManager.FLAG_SHOW_UI)
                "KEY_VOLUMEDOWN" -> audioManager?.adjustVolume(AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI)
                "KEY_MUTE" -> audioManager?.adjustVolume(AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI)
                "KEY_PLAYPAUSE", "KEY_SPACE", "KEY_HEADSETHOOK" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)
                "KEY_NEXTSONG" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_NEXT)
                "KEY_PREVIOUSSONG" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_PREVIOUS)
                "KEY_STOPCD" -> dispatchMediaKey(KeyEvent.KEYCODE_MEDIA_STOP)
                "KEY_UP", "KEY_PAGEUP" -> dispatchScreenScroll("up")
                "KEY_DOWN", "KEY_PAGEDOWN" -> dispatchScreenScroll("down")
                "KEY_LEFT" -> dispatchScreenScroll("left")
                "KEY_RIGHT" -> dispatchScreenScroll("right")
                "KEY_POWER" -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN)
                }
                "KEY_SYSRQ" -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT)
                }
                else -> ConfigRepository.postEvent("Неподдерживаемая клавиша Android: $rest")
            }
            "window" -> when (rest) {
                "next", "prev" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
                "close" -> performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS)
            }
            "drawer" -> {
                if (rest == "toggle:session" && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN)
                } else {
                    performGlobalAction(GLOBAL_ACTION_HOME)
                }
            }
            "mode" -> when {
                rest == "next" -> {
                    ConfigRepository.stepMode(this, 1)
                    RingForegroundService.refreshNotification(this)
                }
                rest == "prev" -> {
                    ConfigRepository.stepMode(this, -1)
                    RingForegroundService.refreshNotification(this)
                }
                rest.startsWith("set:") -> {
                    ConfigRepository.setActiveMode(this, rest.removePrefix("set:"))
                    RingForegroundService.refreshNotification(this)
                }
            }
        }
    }

    private fun dispatchMediaKey(code: Int) {
        val am = audioManager ?: return
        val now = SystemClock.uptimeMillis()
        am.dispatchMediaKeyEvent(KeyEvent(now, now, KeyEvent.ACTION_DOWN, code, 0))
        am.dispatchMediaKeyEvent(KeyEvent(now, now, KeyEvent.ACTION_UP, code, 0))
    }

    private fun dispatchCenterPress() {
        val dm = resources.displayMetrics
        val path = Path().apply { moveTo(dm.widthPixels * 0.5f, dm.heightPixels * 0.5f) }
        val stroke = GestureDescription.StrokeDescription(path, 0, 60)
        dispatchGesture(GestureDescription.Builder().addStroke(stroke).build(), null, null)
    }

    private fun dispatchScreenScroll(direction: String) {
        val dm = resources.displayMetrics
        val w = dm.widthPixels.toFloat()
        val h = dm.heightPixels.toFloat()
        val path = Path()
        when (direction) {
            "up" -> {
                path.moveTo(w * 0.5f, h * 0.72f)
                path.lineTo(w * 0.5f, h * 0.28f)
            }
            "down" -> {
                path.moveTo(w * 0.5f, h * 0.28f)
                path.lineTo(w * 0.5f, h * 0.72f)
            }
            "left" -> {
                path.moveTo(w * 0.80f, h * 0.5f)
                path.lineTo(w * 0.20f, h * 0.5f)
            }
            "right" -> {
                path.moveTo(w * 0.20f, h * 0.5f)
                path.lineTo(w * 0.80f, h * 0.5f)
            }
            else -> return
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 180)
        dispatchGesture(GestureDescription.Builder().addStroke(stroke).build(), null, null)
    }

    private fun androidKeyToRingKey(code: Int, scanCode: Int = 0): String? {
        if (code <= 0 || code == KeyEvent.KEYCODE_UNKNOWN) {
            return if (scanCode > 0) "KEY_SCAN_$scanCode" else null
        }
        return when (code) {
            KeyEvent.KEYCODE_VOLUME_UP -> "KEY_VOLUMEUP"
            KeyEvent.KEYCODE_VOLUME_DOWN -> "KEY_VOLUMEDOWN"
            KeyEvent.KEYCODE_VOLUME_MUTE -> "KEY_MUTE"
            KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> "KEY_PLAYPAUSE"
            KeyEvent.KEYCODE_HEADSETHOOK -> "KEY_HEADSETHOOK"
            KeyEvent.KEYCODE_MEDIA_PLAY -> "KEY_PLAY"
            KeyEvent.KEYCODE_MEDIA_PAUSE -> "KEY_PAUSE"
            KeyEvent.KEYCODE_MEDIA_NEXT -> "KEY_NEXTSONG"
            KeyEvent.KEYCODE_MEDIA_PREVIOUS -> "KEY_PREVIOUSSONG"
            KeyEvent.KEYCODE_MEDIA_STOP -> "KEY_STOPCD"
            KeyEvent.KEYCODE_CAMERA -> "KEY_CAMERA"
            KeyEvent.KEYCODE_POWER -> "KEY_POWER"
            KeyEvent.KEYCODE_DPAD_UP -> "KEY_UP"
            KeyEvent.KEYCODE_DPAD_DOWN -> "KEY_DOWN"
            KeyEvent.KEYCODE_DPAD_LEFT -> "KEY_LEFT"
            KeyEvent.KEYCODE_DPAD_RIGHT -> "KEY_RIGHT"
            KeyEvent.KEYCODE_DPAD_CENTER -> "KEY_DPAD_CENTER"
            KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_NUMPAD_ENTER -> "KEY_ENTER"
            KeyEvent.KEYCODE_ESCAPE -> "KEY_ESC"
            KeyEvent.KEYCODE_SPACE -> "KEY_SPACE"
            KeyEvent.KEYCODE_TAB -> "KEY_TAB"
            KeyEvent.KEYCODE_DEL -> "KEY_BACKSPACE"
            KeyEvent.KEYCODE_FORWARD_DEL -> "KEY_DELETE"
            KeyEvent.KEYCODE_PAGE_UP -> "KEY_PAGEUP"
            KeyEvent.KEYCODE_PAGE_DOWN -> "KEY_PAGEDOWN"
            KeyEvent.KEYCODE_MOVE_HOME -> "KEY_HOME"
            KeyEvent.KEYCODE_MOVE_END -> "KEY_END"
            KeyEvent.KEYCODE_ZOOM_IN -> "KEY_ZOOMIN"
            KeyEvent.KEYCODE_ZOOM_OUT -> "KEY_ZOOMOUT"
            KeyEvent.KEYCODE_BACK -> "KEY_BACK"
            KeyEvent.KEYCODE_HOME -> "KEY_HOMEPAGE"
            KeyEvent.KEYCODE_MENU -> "KEY_MENU"
            in KeyEvent.KEYCODE_A..KeyEvent.KEYCODE_Z -> "KEY_${('A' + (code - KeyEvent.KEYCODE_A))}"
            in KeyEvent.KEYCODE_0..KeyEvent.KEYCODE_9 -> "KEY_${code - KeyEvent.KEYCODE_0}"
            in KeyEvent.KEYCODE_F1..KeyEvent.KEYCODE_F12 -> "KEY_F${code - KeyEvent.KEYCODE_F1 + 1}"
            else -> {
                val raw = KeyEvent.keyCodeToString(code)
                if (raw.startsWith("KEYCODE_")) {
                    val suffix = raw.removePrefix("KEYCODE_").replace(Regex("[^A-Za-z0-9_]"), "_")
                    "KEY_$suffix"
                } else {
                    "ANDROID_$code"
                }
            }
        }
    }
}
