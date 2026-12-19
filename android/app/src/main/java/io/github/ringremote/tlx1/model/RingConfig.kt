package io.github.ringremote.tlx1.model

data class RingSettings(
    val modeButton: String = "KEY_NEXTSONG",
    val holdMs: Int = 700,
    val scrollSensitivity: Float = 0.04f,
    val scrollInvert: Boolean = false,
    val touchInvertX: Boolean = true,
    val touchInvertY: Boolean = true,
    val notify: Boolean = true,
    val defaultMode: String = "scroll"
)

data class RingMode(
    val id: String,
    val name: String,
    val icon: String = "input-mouse-symbolic",
    val touch: String = "gestures",
    val buttons: Map<String, String> = emptyMap(),
    val gestures: Map<String, String> = emptyMap()
)

data class RingConfig(
    val settings: RingSettings = RingSettings(),
    val keymap: Map<String, String> = defaultKeymap,
    val buttons: Map<String, String> = defaultButtonLabels,
    val modes: List<RingMode> = defaultModes()
)

data class PhysicalSlot(
    val slot: String,
    val glyph: String,
    val label: String,
    val defaultKey: String
)

data class ActionPreset(
    val raw: String,
    val label: String
)

val physicalSlots = listOf(
    PhysicalSlot("up", "▲", "Вверх", "KEY_VOLUMEUP"),
    PhysicalSlot("left", "◄", "Влево", "KEY_PREVIOUSSONG"),
    PhysicalSlot("center", "●", "Центр", "KEY_PLAYPAUSE"),
    PhysicalSlot("right", "►", "Вправо", "KEY_NEXTSONG"),
    PhysicalSlot("down", "▼", "Вниз", "KEY_VOLUMEDOWN"),
    PhysicalSlot("power", "PWR", "Питание", "KEY_POWER"),
    PhysicalSlot("camera", "CAM", "Камера", "KEY_CAMERA")
)

val defaultKeymap: Map<String, String> = physicalSlots.associate { it.slot to it.defaultKey }

val defaultButtonLabels: Map<String, String> = mapOf(
    "KEY_VOLUMEUP" to "Вверх",
    "KEY_VOLUMEDOWN" to "Вниз",
    "KEY_PREVIOUSSONG" to "Влево",
    "KEY_NEXTSONG" to "Вправо",
    "KEY_PLAYPAUSE" to "Центр",
    "KEY_POWER" to "Питание",
    "KEY_CAMERA" to "Камера",
    "KEY_MUTE" to "Mute",
    "KEY_HOMEPAGE" to "Домой",
    "KEY_BACK" to "Назад",
    "KEY_MENU" to "Меню",
    "KEY_ENTER" to "Enter"
)

val gestureLabels: List<Pair<String, String>> = listOf(
    "tap" to "Тап по поверхности",
    "double_tap" to "Двойной тап",
    "hold" to "Удержание поверхности",
    "swipe_up" to "Свайп вверх",
    "swipe_down" to "Свайп вниз",
    "swipe_left" to "Свайп влево",
    "swipe_right" to "Свайп вправо"
)

val actionPresets: List<ActionPreset> = listOf(
    ActionPreset("none", "Ничего"),
    ActionPreset("volume_up", "Громкость +"),
    ActionPreset("volume_down", "Громкость −"),
    ActionPreset("volume_mute", "Mute"),
    ActionPreset("media_play_pause", "Медиа: Пауза / Play"),
    ActionPreset("media_next", "Медиа: След. трек"),
    ActionPreset("media_prev", "Медиа: Пред. трек"),
    ActionPreset("media_stop", "Медиа: Стоп"),
    ActionPreset("scroll:up:3", "Свайп / скролл вверх"),
    ActionPreset("scroll:down:3", "Свайп / скролл вниз"),
    ActionPreset("scroll:left:3", "Свайп / скролл влево"),
    ActionPreset("scroll:right:3", "Свайп / скролл вправо"),
    ActionPreset("click:left", "Тап по центру экрана"),
    ActionPreset("key:KEY_BACK", "Навигация: Назад"),
    ActionPreset("key:KEY_HOMEPAGE", "Навигация: Домой"),
    ActionPreset("window:next", "Недавние приложения"),
    ActionPreset("window:close", "Уведомления"),
    ActionPreset("drawer:toggle:session", "Блокировка экрана"),
    ActionPreset("mode:next", "Режим: следующий"),
    ActionPreset("mode:prev", "Режим: предыдущий")
)

fun actionSummary(raw: String): String {
    actionPresets.firstOrNull { it.raw == raw }?.let { return it.label }
    return when {
        raw == "none" || raw.isBlank() -> "—"
        raw.startsWith("scroll:") -> "Скролл"
        raw.startsWith("url:") -> raw.removePrefix("url:").take(14)
        raw.startsWith("app:") -> raw.removePrefix("app:").substringAfterLast('.').take(14)
        raw.startsWith("key:") -> raw.removePrefix("key:KEY_").take(14)
        raw.startsWith("mode:set:") -> "Режим..."
        else -> raw.take(14)
    }
}

fun defaultModes(): List<RingMode> = listOf(
    RingMode(
        id = "scroll",
        name = "Скролл и медиа",
        icon = "input-mouse-symbolic",
        touch = "scroll",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "scroll:up:3",
            "KEY_VOLUMEDOWN" to "scroll:down:3",
            "KEY_PREVIOUSSONG" to "media_prev",
            "KEY_NEXTSONG" to "media_next",
            "KEY_PLAYPAUSE" to "media_play_pause",
            "KEY_CAMERA" to "click:left",
            "KEY_POWER" to "drawer:toggle:session"
        ),
        gestures = mapOf(
            "tap" to "media_play_pause",
            "double_tap" to "volume_mute",
            "swipe_up" to "scroll:up:3",
            "swipe_down" to "scroll:down:3",
            "swipe_left" to "scroll:left:3",
            "swipe_right" to "scroll:right:3"
        )
    ),
    RingMode(
        id = "video",
        name = "Лента и видео",
        icon = "media-playback-start-symbolic",
        touch = "gestures",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "volume_up",
            "KEY_VOLUMEDOWN" to "volume_down",
            "KEY_PREVIOUSSONG" to "scroll:down:3",
            "KEY_NEXTSONG" to "scroll:up:3",
            "KEY_PLAYPAUSE" to "media_play_pause",
            "KEY_CAMERA" to "key:KEY_BACK",
            "KEY_POWER" to "key:KEY_HOMEPAGE"
        ),
        gestures = mapOf(
            "tap" to "click:left",
            "double_tap" to "media_play_pause",
            "hold" to "window:next",
            "swipe_up" to "scroll:up:3",
            "swipe_down" to "scroll:down:3"
        )
    ),
    RingMode(
        id = "nav",
        name = "Навигация",
        icon = "preferences-system-windows-symbolic",
        touch = "gestures",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "volume_up",
            "KEY_VOLUMEDOWN" to "volume_down",
            "KEY_PREVIOUSSONG" to "key:KEY_BACK",
            "KEY_NEXTSONG" to "window:next",
            "KEY_PLAYPAUSE" to "key:KEY_HOMEPAGE",
            "KEY_CAMERA" to "window:close",
            "KEY_POWER" to "drawer:toggle:session"
        ),
        gestures = mapOf(
            "tap" to "click:left",
            "double_tap" to "key:KEY_BACK",
            "hold" to "window:next"
        )
    )
)

object TomlCodec {
    fun encode(cfg: RingConfig): String = buildString {
        appendLine("# Конфигурация миниатюрного пульта TL-X1 (ring-remote v1.0.0).")
        appendLine("# Общий формат для Linux, Windows и Android.")
        appendLine()
        appendLine("[settings]")
        appendLine("mode_button = ${q(cfg.settings.modeButton)}")
        appendLine("hold_ms = ${cfg.settings.holdMs}")
        appendLine("scroll_sensitivity = ${cfg.settings.scrollSensitivity}")
        appendLine("scroll_invert = ${cfg.settings.scrollInvert}")
        appendLine("touch_invert_x = ${cfg.settings.touchInvertX}")
        appendLine("touch_invert_y = ${cfg.settings.touchInvertY}")
        appendLine("notify = ${cfg.settings.notify}")
        appendLine("default_mode = ${q(cfg.settings.defaultMode)}")
        appendLine()
        appendLine("[keymap]")
        cfg.keymap.forEach { (k, v) -> appendLine("$k = ${q(v)}") }
        appendLine()
        appendLine("[buttons]")
        cfg.buttons.forEach { (k, v) -> appendLine("$k = ${q(v)}") }
        cfg.modes.forEach { mode ->
            appendLine()
            appendLine("[[modes]]")
            appendLine("id = ${q(mode.id)}")
            appendLine("name = ${q(mode.name)}")
            appendLine("icon = ${q(mode.icon)}")
            appendLine("touch = ${q(mode.touch)}")
            appendLine()
            appendLine("[modes.buttons]")
            mode.buttons.forEach { (k, v) -> appendLine("$k = ${q(v)}") }
            appendLine()
            appendLine("[modes.gestures]")
            mode.gestures.forEach { (k, v) -> appendLine("$k = ${q(v)}") }
        }
    }

    fun decode(raw: String): RingConfig {
        val text = raw.removePrefix("\uFEFF")
        var section = ""
        var modeButton = "KEY_NEXTSONG"
        var holdMs = 700
        var sens = 0.04f
        var scrollInvert = false
        var txInv = true
        var tyInv = true
        var notify = true
        var defaultMode = "scroll"

        val keymap = defaultKeymap.toMutableMap()
        val buttons = defaultButtonLabels.toMutableMap()
        val modes = mutableListOf<MutableMode>()
        var currentMode: MutableMode? = null

        text.lineSequence().forEach { lineRaw ->
            val line = lineRaw.trim()
            if (line.isEmpty() || line.startsWith("#")) return@forEach
            if (line == "[[modes]]") {
                currentMode = MutableMode()
                modes.add(currentMode!!)
                section = "modes"
                return@forEach
            }
            if (line.startsWith("[") && line.endsWith("]")) {
                section = line.removeSurrounding("[", "]").trim()
                return@forEach
            }
            val eqIdx = line.indexOf('=')
            if (eqIdx <= 0) return@forEach
            val key = unq(line.substring(0, eqIdx).trim())
            val valStr = line.substring(eqIdx + 1).trim()
            val value = unq(valStr)

            when (section) {
                "settings" -> when (key) {
                    "mode_button" -> modeButton = value.uppercase()
                    "hold_ms" -> holdMs = value.toIntOrNull()?.coerceIn(250, 3000) ?: holdMs
                    "scroll_sensitivity" -> sens = value.toFloatOrNull()?.coerceIn(0.001f, 0.5f) ?: sens
                    "scroll_invert" -> scrollInvert = value.equals("true", ignoreCase = true)
                    "touch_invert_x" -> txInv = value.equals("true", ignoreCase = true)
                    "touch_invert_y" -> tyInv = value.equals("true", ignoreCase = true)
                    "notify" -> notify = value.equals("true", ignoreCase = true)
                    "default_mode" -> defaultMode = value
                }
                "keymap" -> keymap[key] = value.uppercase()
                "buttons" -> buttons[key.uppercase()] = value
                "modes" -> currentMode?.let { m ->
                    when (key) {
                        "id" -> m.id = value
                        "name" -> m.name = value
                        "icon" -> m.icon = value
                        "touch" -> m.touch = value
                    }
                }
                "modes.buttons" -> currentMode?.buttons?.set(key.uppercase(), value)
                "modes.gestures" -> currentMode?.gestures?.set(key, value)
            }
        }

        val parsedModes = modes.mapIndexed { idx, m ->
            RingMode(
                id = m.id.ifBlank { "mode_${idx + 1}" },
                name = m.name.ifBlank { "Режим ${idx + 1}" },
                icon = m.icon.ifBlank { "input-mouse-symbolic" },
                touch = if (m.touch in listOf("scroll", "gestures", "off")) m.touch else "gestures",
                buttons = m.buttons.toMap(),
                gestures = m.gestures.toMap()
            )
        }.ifEmpty { defaultModes() }

        val validDefault = if (parsedModes.any { it.id == defaultMode }) defaultMode else parsedModes.first().id
        return RingConfig(
            settings = RingSettings(modeButton, holdMs, sens, scrollInvert, txInv, tyInv, notify, validDefault),
            keymap = keymap,
            buttons = buttons,
            modes = parsedModes
        )
    }

    private fun q(s: String): String {
        val escaped = s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n")
        return "\"$escaped\""
    }

    private fun unq(s: String): String {
        if (s.length >= 2 && s.startsWith("\"") && s.endsWith("\"")) {
            return s.substring(1, s.length - 1)
                .replace("\\n", "\n")
                .replace("\\\"", "\"")
                .replace("\\\\", "\\")
        }
        return s
    }

    private class MutableMode(
        var id: String = "",
        var name: String = "",
        var icon: String = "input-mouse-symbolic",
        var touch: String = "gestures",
        val buttons: MutableMap<String, String> = mutableMapOf(),
        val gestures: MutableMap<String, String> = mutableMapOf()
    )
}
