package io.github.ringremote.tlx1.model

data class RingSettings(
    val modeButton: String = "KEY_NEXTSONG",
    val holdMs: Int = 700,
    val scrollInvert: Boolean = false,
    val notify: Boolean = true,
    val defaultMode: String = "media",
    val backgroundService: Boolean = true
)

data class RingMode(
    val id: String,
    val name: String,
    val icon: String = "audio-headphones-symbolic",
    val buttons: Map<String, String> = emptyMap()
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
    PhysicalSlot("center", "♡", "Центр (♡)", "KEY_PLAYPAUSE"),
    PhysicalSlot("right", "►", "Вправо", "KEY_NEXTSONG"),
    PhysicalSlot("down", "▼", "Вниз", "KEY_VOLUMEDOWN"),
    PhysicalSlot("power", "⏻", "Питание", "KEY_POWER"),
    PhysicalSlot("camera", "CAM", "Камера", "KEY_CAMERA")
)

val defaultKeymap: Map<String, String> = physicalSlots.associate { it.slot to it.defaultKey }

val defaultButtonLabels: Map<String, String> = mapOf(
    "KEY_VOLUMEUP" to "Вверх",
    "KEY_VOLUMEDOWN" to "Вниз",
    "KEY_PREVIOUSSONG" to "Влево",
    "KEY_NEXTSONG" to "Вправо",
    "KEY_PLAYPAUSE" to "Центр (♡)",
    "KEY_POWER" to "Питание",
    "KEY_CAMERA" to "Камера"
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
    ActionPreset("scroll:up:3", "Прокрутка экрана вверх"),
    ActionPreset("scroll:down:3", "Прокрутка экрана вниз"),
    ActionPreset("scroll:left:3", "Прокрутка экрана влево"),
    ActionPreset("scroll:right:3", "Прокрутка экрана вправо"),
    ActionPreset("click:left", "Нажатие по центру экрана"),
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
        id = "media",
        name = "Медиа",
        icon = "audio-headphones-symbolic",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "volume_up",
            "KEY_VOLUMEDOWN" to "volume_down",
            "KEY_PREVIOUSSONG" to "media_prev",
            "KEY_NEXTSONG" to "media_next",
            "KEY_PLAYPAUSE" to "media_play_pause",
            "KEY_CAMERA" to "click:left",
            "KEY_POWER" to "drawer:toggle:session"
        )
    ),
    RingMode(
        id = "video",
        name = "Лента и видео",
        icon = "media-playback-start-symbolic",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "scroll:up:3",
            "KEY_VOLUMEDOWN" to "scroll:down:3",
            "KEY_PREVIOUSSONG" to "media_prev",
            "KEY_NEXTSONG" to "media_next",
            "KEY_PLAYPAUSE" to "media_play_pause",
            "KEY_CAMERA" to "key:KEY_BACK",
            "KEY_POWER" to "key:KEY_HOMEPAGE"
        )
    ),
    RingMode(
        id = "nav",
        name = "Навигация",
        icon = "preferences-system-windows-symbolic",
        buttons = mapOf(
            "KEY_VOLUMEUP" to "volume_up",
            "KEY_VOLUMEDOWN" to "volume_down",
            "KEY_PREVIOUSSONG" to "key:KEY_BACK",
            "KEY_NEXTSONG" to "window:next",
            "KEY_PLAYPAUSE" to "key:KEY_HOMEPAGE",
            "KEY_CAMERA" to "window:close",
            "KEY_POWER" to "drawer:toggle:session"
        )
    )
)

object TomlCodec {
    fun encode(cfg: RingConfig): String = buildString {
        appendLine("# Конфигурация 7-кнопочного пульта TL-X1 (ring-remote v1.0.0).")
        appendLine("# Общий формат для Linux, Windows и Android.")
        appendLine()
        appendLine("[settings]")
        appendLine("mode_button = ${q(cfg.settings.modeButton)}")
        appendLine("hold_ms = ${cfg.settings.holdMs}")
        appendLine("scroll_invert = ${cfg.settings.scrollInvert}")
        appendLine("notify = ${cfg.settings.notify}")
        appendLine("default_mode = ${q(cfg.settings.defaultMode)}")
        appendLine("background_service = ${cfg.settings.backgroundService}")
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
            appendLine()
            appendLine("[modes.buttons]")
            mode.buttons.forEach { (k, v) -> appendLine("$k = ${q(v)}") }
        }
    }

    /** Декодирует config.toml, мягко игнорируя устаревшие секции и поля старых версий. */
    fun decode(raw: String): RingConfig {
        val text = raw.removePrefix("\uFEFF")
        var section = ""
        var modeButton = "KEY_NEXTSONG"
        var holdMs = 700
        var scrollInvert = false
        var notify = true
        var defaultMode = "media"
        var backgroundService = true

        val keymap = defaultKeymap.toMutableMap()
        val buttons = defaultButtonLabels.toMutableMap()
        val modes = mutableListOf<MutableMode>()
        var currentMode: MutableMode? = null

        text.lineSequence().forEach { lineRaw ->
            val line = stripInlineComment(lineRaw).trim()
            if (line.isEmpty()) return@forEach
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
                    "scroll_invert" -> scrollInvert = value.equals("true", ignoreCase = true)
                    "notify" -> notify = value.equals("true", ignoreCase = true)
                    "default_mode" -> defaultMode = value
                    "background_service" -> backgroundService = value.equals("true", ignoreCase = true)
                }
                "keymap" -> if (key in defaultKeymap) keymap[key] = value.uppercase()
                "buttons" -> buttons[key.uppercase()] = value
                "modes" -> currentMode?.let { m ->
                    when (key) {
                        "id" -> m.id = value
                        "name" -> m.name = value
                        "icon" -> m.icon = value
                    }
                }
                "modes.buttons" -> currentMode?.buttons?.set(key.uppercase(), value)
            }
        }

        val knownKeys = defaultButtonLabels.keys + keymap.values
        val filteredButtons = buttons.filterKeys { it in knownKeys }

        val parsedModes = modes.mapIndexed { idx, m ->
            RingMode(
                id = m.id.ifBlank { "mode_${idx + 1}" },
                name = m.name.ifBlank { "Режим ${idx + 1}" },
                icon = m.icon.ifBlank { "audio-headphones-symbolic" },
                buttons = m.buttons.toMap()
            )
        }.ifEmpty { defaultModes() }

        val validDefault = if (parsedModes.any { it.id == defaultMode }) defaultMode else parsedModes.first().id
        return RingConfig(
            settings = RingSettings(modeButton, holdMs, scrollInvert, notify, validDefault, backgroundService),
            keymap = keymap,
            buttons = filteredButtons,
            modes = parsedModes
        )
    }

    private fun stripInlineComment(raw: String): String {
        var inDouble = false
        var inSingle = false
        var escape = false
        for (i in raw.indices) {
            val ch = raw[i]
            if (escape) {
                escape = false
                continue
            }
            if (ch == '\\' && inDouble) {
                escape = true
                continue
            }
            if (ch == '"' && !inSingle) inDouble = !inDouble
            else if (ch == '\'' && !inDouble) inSingle = !inSingle
            else if (ch == '#' && !inDouble && !inSingle) return raw.substring(0, i)
        }
        return raw
    }

    private fun q(s: String): String {
        val escaped = s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n")
        return "\"$escaped\""
    }

    private fun unq(s: String): String {
        if (s.length >= 2 && s.startsWith("'") && s.endsWith("'")) {
            return s.substring(1, s.length - 1)
        }
        if (s.length >= 2 && s.startsWith("\"") && s.endsWith("\"")) {
            val inner = s.substring(1, s.length - 1)
            val sb = StringBuilder(inner.length)
            var i = 0
            while (i < inner.length) {
                val c = inner[i]
                if (c == '\\' && i + 1 < inner.length) {
                    val nxt = inner[i + 1]
                    when (nxt) {
                        'n' -> sb.append('\n')
                        'r' -> sb.append('\r')
                        't' -> sb.append('\t')
                        '"' -> sb.append('"')
                        '\\' -> sb.append('\\')
                        else -> {
                            sb.append('\\')
                            sb.append(nxt)
                        }
                    }
                    i += 2
                } else {
                    sb.append(c)
                    i += 1
                }
            }
            return sb.toString()
        }
        return s
    }

    private class MutableMode(
        var id: String = "",
        var name: String = "",
        var icon: String = "audio-headphones-symbolic",
        val buttons: MutableMap<String, String> = mutableMapOf()
    )
}
