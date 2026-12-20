package io.github.ringremote.tlx1.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import io.github.ringremote.tlx1.data.ConfigRepository

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        val action = intent?.action ?: return
        if (action == Intent.ACTION_BOOT_COMPLETED || action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            val cfg = ConfigRepository.ensureLoaded(context)
            if (cfg.settings.backgroundService) {
                RingForegroundService.sync(context)
            }
        }
    }
}
