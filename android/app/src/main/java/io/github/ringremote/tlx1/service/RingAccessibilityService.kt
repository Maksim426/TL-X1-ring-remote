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

    private val handler = Handler(Looper.getMainLooper())
    private val holdRunnables = mutableMapOf<String, Runnable>()
    private val holdFired = mutableSetOf<String>()
    private var audioManager: AudioManager? = null

    override fun onServiceConnected() {
        super.onServiceConnected()
        audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        ConfigRepository.ensureLoaded(this)
        ConfigRepository.postEvent("Служба TL-X1 активна")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Реагируем на аппаратные клавиши пульта в onKeyEvent
    }

    private fun clearHoldTimers() {
        holdRunnables.values.forEach { handler.removeCallbacks(it) }
        holdRunnables.clear()
        holdFired.clear()
    }

    override fun onInterrupt() {
        clearHoldTimers()
    }

    override fun onUnbind(intent: Intent?): Boolean {
        clearHoldTimers()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        clearHoldTimers()
        super.onDestroy()
    }

    override fun onKeyEvent(event: KeyEvent): Boolean {
        val cfg = ConfigRepository.ensureLoaded(this)
        val keyName = androidKeyToRingKey(event.keyCode) ?: return false

        // Защита от повторного перехвата программно инжектированных событий без физического устройства
        if (event.device == null && event.deviceId < 0) return false

        val isTlx1Device = event.device?.name?.contains("TL-X1", ignoreCase = true) == true
        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
            if (isTlx1Device || keyName !in setOf("KEY_VOLUMEUP", "KEY_VOLUMEDOWN", "KEY_POWER")) {
                if (ConfigRepository.consumeLearning(keyName)) {
                    return true
                }
            }
        }

        val modeBtn = cfg.settings.modeButton
        val mapped = cfg.keymap.values.contains(keyName) || keyName == modeBtn
        if (!mapped) return false
        if (!isTlx1Device && keyName in setOf("KEY_VOLUMEUP", "KEY_VOLUMEDOWN", "KEY_POWER")) {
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
            "key" -> when (rest.uppercase()) {
                "KEY_BACK" -> performGlobalAction(GLOBAL_ACTION_BACK)
                "KEY_HOMEPAGE" -> performGlobalAction(GLOBAL_ACTION_HOME)
                "KEY_ENTER" -> dispatchCenterPress()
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
                rest == "next" -> ConfigRepository.stepMode(this, 1)
                rest == "prev" -> ConfigRepository.stepMode(this, -1)
                rest.startsWith("set:") -> ConfigRepository.setActiveMode(this, rest.removePrefix("set:"))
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

    private fun androidKeyToRingKey(code: Int): String? = when (code) {
        KeyEvent.KEYCODE_VOLUME_UP -> "KEY_VOLUMEUP"
        KeyEvent.KEYCODE_VOLUME_DOWN -> "KEY_VOLUMEDOWN"
        KeyEvent.KEYCODE_VOLUME_MUTE -> "KEY_MUTE"
        KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> "KEY_PLAYPAUSE"
        KeyEvent.KEYCODE_MEDIA_NEXT -> "KEY_NEXTSONG"
        KeyEvent.KEYCODE_MEDIA_PREVIOUS -> "KEY_PREVIOUSSONG"
        KeyEvent.KEYCODE_CAMERA -> "KEY_CAMERA"
        KeyEvent.KEYCODE_POWER -> "KEY_POWER"
        KeyEvent.KEYCODE_DPAD_UP -> "KEY_UP"
        KeyEvent.KEYCODE_DPAD_DOWN -> "KEY_DOWN"
        KeyEvent.KEYCODE_DPAD_LEFT -> "KEY_LEFT"
        KeyEvent.KEYCODE_DPAD_RIGHT -> "KEY_RIGHT"
        KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> "KEY_ENTER"
        KeyEvent.KEYCODE_BACK -> "KEY_BACK"
        KeyEvent.KEYCODE_HOME -> "KEY_HOMEPAGE"
        KeyEvent.KEYCODE_MENU -> "KEY_MENU"
        else -> null
    }
}
