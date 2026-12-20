package io.github.ringremote.tlx1.service

import android.Manifest
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import android.text.TextUtils
import androidx.core.content.ContextCompat

data class DeviceStatus(
    val bluetoothPermissionGranted: Boolean,
    val pairedTlx1Devices: List<String>,
    val accessibilityEnabled: Boolean,
    val accessibilityConnected: Boolean = false,
    val foregroundServiceRunning: Boolean = false,
    val ignoringBatteryOptimizations: Boolean = false,
    val notificationsGranted: Boolean = true
)

object BluetoothMonitor {
    internal fun isTlx1DeviceName(name: String?): Boolean {
        val raw = name?.uppercase() ?: return false
        val compact = raw.replace("-", "").replace("_", "").replace(" ", "")
        return raw.contains("TL-X1") || compact.contains("TLX1")
    }

    fun getStatus(context: Context): DeviceStatus {
        val hasPerm = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            ContextCompat.checkSelfPermission(context, Manifest.permission.BLUETOOTH_CONNECT) ==
                PackageManager.PERMISSION_GRANTED
        } else {
            true
        }

        val notifPerm = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED
        } else {
            true
        }

        val pm = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
        val ignoringBattery = pm?.isIgnoringBatteryOptimizations(context.packageName) ?: false

        val devices = if (hasPerm) {
            runCatching {
                val bm = context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
                bm?.adapter?.bondedDevices
                    ?.mapNotNull { dev ->
                        val name = dev.name ?: return@mapNotNull null
                        if (isTlx1DeviceName(name)) name else null
                    }
                    ?.sorted()
                    .orEmpty()
            }.getOrDefault(emptyList())
        } else {
            emptyList()
        }

        return DeviceStatus(
            bluetoothPermissionGranted = hasPerm,
            pairedTlx1Devices = devices,
            accessibilityEnabled = isAccessibilityEnabled(context),
            accessibilityConnected = RingAccessibilityService.instance != null,
            foregroundServiceRunning = RingForegroundService.isRunning(),
            ignoringBatteryOptimizations = ignoringBattery,
            notificationsGranted = notifPerm
        )
    }

    fun isAccessibilityEnabled(context: Context): Boolean {
        val clsName = RingAccessibilityService::class.java.name
        val shortName = clsName.removePrefix(context.packageName)
        val expectedFull = "${context.packageName}/$clsName"
        val expectedShort = "${context.packageName}/$shortName"
        val enabled = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        val splitter = TextUtils.SimpleStringSplitter(':')
        splitter.setString(enabled)
        while (splitter.hasNext()) {
            val item = splitter.next()
            if (item.equals(expectedFull, ignoreCase = true) || item.equals(expectedShort, ignoreCase = true)) {
                return true
            }
        }
        return false
    }
}
