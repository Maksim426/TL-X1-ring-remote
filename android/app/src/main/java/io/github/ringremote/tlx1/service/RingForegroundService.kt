package io.github.ringremote.tlx1.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import io.github.ringremote.tlx1.MainActivity
import io.github.ringremote.tlx1.R
import io.github.ringremote.tlx1.data.ConfigRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class RingForegroundService : Service() {

    companion object {
        private const val CHANNEL_ID = "tlx1_background_channel"
        private const val NOTIF_ID = 1042

        const val ACTION_SYNC = "io.github.ringremote.tlx1.ACTION_SYNC"
        const val ACTION_NEXT_MODE = "io.github.ringremote.tlx1.ACTION_NEXT_MODE"
        const val ACTION_STOP = "io.github.ringremote.tlx1.ACTION_STOP"

        private val _isRunning = MutableStateFlow(false)
        val isRunningFlow: StateFlow<Boolean> = _isRunning.asStateFlow()

        fun isRunning(): Boolean = _isRunning.value

        fun sync(context: Context): Boolean {
            val cfg = ConfigRepository.ensureLoaded(context)
            return if (cfg.settings.backgroundService) {
                start(context)
            } else {
                stop(context)
                true
            }
        }

        fun start(context: Context): Boolean {
            val appCtx = context.applicationContext
            val intent = Intent(appCtx, RingForegroundService::class.java).apply {
                action = ACTION_SYNC
            }
            return runCatching {
                ContextCompat.startForegroundService(appCtx, intent)
                true
            }.getOrDefault(false)
        }

        fun refreshNotification(context: Context) {
            if (!_isRunning.value) return
            start(context)
        }

        fun stop(context: Context) {
            val appCtx = context.applicationContext
            appCtx.stopService(Intent(appCtx, RingForegroundService::class.java))
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ensureChannel()
        _isRunning.value = true
        promoteForeground()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        ConfigRepository.ensureLoaded(this)
        when (intent?.action) {
            ACTION_STOP -> {
                ConfigRepository.update(this) { latest ->
                    latest.copy(settings = latest.settings.copy(backgroundService = false))
                }
                ConfigRepository.postEvent("Фоновый сервис остановлен пользователем")
                stopForegroundCompat()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_NEXT_MODE -> {
                val nextName = ConfigRepository.stepMode(this, 1)
                if (nextName.isNotBlank()) {
                    ConfigRepository.postEvent("Фон · режим: $nextName")
                }
            }
        }
        promoteForeground()
        return START_STICKY
    }

    override fun onDestroy() {
        _isRunning.value = false
        super.onDestroy()
    }

    private fun promoteForeground() {
        val notif = buildNotification()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIF_ID, notif)
        }
    }

    private fun stopForegroundCompat() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } else {
            @Suppress("DEPRECATION")
            stopForeground(true)
        }
    }

    private fun ensureChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
            val existing = nm.getNotificationChannel(CHANNEL_ID)
            if (existing == null) {
                val ch = NotificationChannel(
                    CHANNEL_ID,
                    getString(R.string.fg_channel_name),
                    NotificationManager.IMPORTANCE_LOW
                ).apply {
                    description = getString(R.string.fg_channel_desc)
                    setShowBadge(false)
                    enableVibration(false)
                    setSound(null, null)
                }
                nm.createNotificationChannel(ch)
            }
        }
    }

    private fun buildNotification(): Notification {
        val cfg = ConfigRepository.ensureLoaded(this)
        val activeId = ConfigRepository.activeModeId.value
        val modeName = cfg.modes.firstOrNull { it.id == activeId }?.name
            ?: cfg.modes.firstOrNull()?.name
            ?: "Медиа"
        val svcState = if (RingAccessibilityService.instance != null) {
            "Перехват активен"
        } else {
            "Ожидает включения спец. возможностей"
        }

        val openIntent = PendingIntent.getActivity(
            this,
            0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val nextIntent = PendingIntent.getService(
            this,
            1,
            Intent(this, RingForegroundService::class.java).apply { action = ACTION_NEXT_MODE },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val stopIntent = PendingIntent.getService(
            this,
            2,
            Intent(this, RingForegroundService::class.java).apply { action = ACTION_STOP },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_ring_notif)
            .setContentTitle("Пульт TL-X1 · в фоне")
            .setContentText("Режим: $modeName · $svcState")
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setContentIntent(openIntent)
            .addAction(0, "След. режим", nextIntent)
            .addAction(0, "Выкл. фон", stopIntent)
            .build()
    }
}
