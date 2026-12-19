package io.github.ringremote.tlx1.data

import android.content.Context
import io.github.ringremote.tlx1.model.RingConfig
import io.github.ringremote.tlx1.model.TomlCodec
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File

object ConfigRepository {
    private const val FILE_NAME = "config.toml"
    private const val PREFS_NAME = "tlx1_prefs"
    private const val KEY_ACTIVE_MODE = "active_mode_id"

    private val _configFlow = MutableStateFlow(RingConfig())
    val configFlow: StateFlow<RingConfig> = _configFlow.asStateFlow()

    private val _activeModeId = MutableStateFlow("media")
    val activeModeId: StateFlow<String> = _activeModeId.asStateFlow()

    private val _lastEvent = MutableStateFlow("")
    val lastEvent: StateFlow<String> = _lastEvent.asStateFlow()

    private val _recentEvents = MutableStateFlow<List<String>>(emptyList())
    val recentEvents: StateFlow<List<String>> = _recentEvents.asStateFlow()

    private val _learningCallback = MutableStateFlow<((String) -> Unit)?>(null)
    val learningCallback: StateFlow<((String) -> Unit)?> = _learningCallback.asStateFlow()

    @Volatile
    private var loaded = false

    @Volatile
    private var learnUntilMs = 0L

    fun ensureLoaded(context: Context): RingConfig {
        if (loaded) return _configFlow.value
        val file = File(context.filesDir, FILE_NAME)
        val cfg = if (file.exists()) {
            runCatching { TomlCodec.decode(file.readText(Charsets.UTF_8)) }.getOrElse {
                postEvent("Ошибка чтения config.toml — загружены стандартные режимы")
                RingConfig()
            }
        } else {
            RingConfig().also { saveInternal(context, it) }
        }
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val savedActive = prefs.getString(KEY_ACTIVE_MODE, cfg.settings.defaultMode) ?: cfg.settings.defaultMode
        _configFlow.value = cfg
        _activeModeId.value = if (cfg.modes.any { it.id == savedActive }) savedActive else cfg.modes.first().id
        loaded = true
        return cfg
    }

    fun save(context: Context, cfg: RingConfig) {
        _configFlow.value = cfg
        saveInternal(context, cfg)
        if (cfg.modes.none { it.id == _activeModeId.value }) {
            setActiveMode(context, cfg.modes.first().id)
        }
    }

    fun update(context: Context, transform: (RingConfig) -> RingConfig) {
        val next = transform(_configFlow.value)
        save(context, next)
    }

    fun setActiveMode(context: Context, modeId: String) {
        _activeModeId.value = modeId
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_ACTIVE_MODE, modeId)
            .apply()
    }

    fun stepMode(context: Context, delta: Int): String {
        val modes = _configFlow.value.modes
        if (modes.isEmpty()) return ""
        val idx = modes.indexOfFirst { it.id == _activeModeId.value }.takeIf { it >= 0 } ?: 0
        val next = modes[(idx + delta + modes.size) % modes.size]
        setActiveMode(context, next.id)
        postEvent("Режим: ${next.name}")
        return next.name
    }

    fun postEvent(text: String) {
        _lastEvent.value = text
    }

    fun recordSignal(text: String) {
        val next = (_recentEvents.value + text).takeLast(15)
        _recentEvents.value = next
    }

    fun startLearning(onLearned: (String) -> Unit) {
        synchronized(this) {
            learnUntilMs = System.currentTimeMillis() + 10_000L
            _learningCallback.value = onLearned
        }
        postEvent("Нажмите кнопку на пульте TL-X1 (10 с)...")
    }

    fun isLearning(): Boolean {
        expireLearningIfNeeded()
        return _learningCallback.value != null
    }

    fun expireLearningIfNeeded() {
        val expired = synchronized(this) {
            if (_learningCallback.value != null && System.currentTimeMillis() > learnUntilMs) {
                _learningCallback.value = null
                learnUntilMs = 0L
                true
            } else {
                false
            }
        }
        if (expired) {
            postEvent("Время ожидания определения кнопки истекло")
        }
    }

    fun consumeLearning(keyName: String): Boolean {
        val cb: ((String) -> Unit)?
        val expired: Boolean
        synchronized(this) {
            val current = _learningCallback.value ?: return false
            if (System.currentTimeMillis() > learnUntilMs) {
                _learningCallback.value = null
                learnUntilMs = 0L
                cb = null
                expired = true
            } else {
                _learningCallback.value = null
                learnUntilMs = 0L
                cb = current
                expired = false
            }
        }
        if (expired) {
            postEvent("Время ожидания определения кнопки истекло")
            return false
        }
        postEvent("Определена кнопка: $keyName")
        cb?.invoke(keyName)
        return true
    }

    fun cancelLearning() {
        synchronized(this) {
            _learningCallback.value = null
            learnUntilMs = 0L
        }
        postEvent("Определение кнопки отменено")
    }

    fun exportToml(): String = TomlCodec.encode(_configFlow.value)

    fun importToml(context: Context, raw: String): RingConfig {
        val cfg = TomlCodec.decode(raw)
        save(context, cfg)
        setActiveMode(context, cfg.settings.defaultMode)
        return cfg
    }

    private fun saveInternal(context: Context, cfg: RingConfig) {
        val file = File(context.filesDir, FILE_NAME)
        val tmp = File(context.filesDir, "$FILE_NAME.tmp")
        val content = TomlCodec.encode(cfg)
        tmp.writeText(content, Charsets.UTF_8)
        if (!tmp.renameTo(file)) {
            file.writeText(content, Charsets.UTF_8)
            tmp.delete()
        }
    }
}
