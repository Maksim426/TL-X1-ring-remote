package io.github.ringremote.tlx1.service

import android.Manifest
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import android.text.TextUtils
import androidx.core.content.ContextCompat

data class DeviceStatus(
    val bluetoothPermissionGranted: Boolean,
    val pairedTlx1Devices: List<String>,
    val accessibilityEnabled: Boolean
)

object BluetoothMonitor {
    fun getStatus(context: Context): DeviceStatus {
        val hasPerm = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            ContextCompat.checkSelfPermission(context, Manifest.permission.BLUETOOTH_CONNECT) ==
                PackageManager.PERMISSION_GRANTED
        } else {
            true
        }

        val devices = if (hasPerm) {
            runCatching {
                val bm = context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
                bm?.adapter?.bondedDevices
                    ?.mapNotNull { dev ->
                        val name = dev.name ?: return@mapNotNull null
                        if (name.contains("TL-X1", ignoreCase = true)) name else null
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
            accessibilityEnabled = isAccessibilityEnabled(context)
        )
    }

    fun isAccessibilityEnabled(context: Context): Boolean {
        val expected = "${context.packageName}/${RingAccessibilityService::class.java.name}"
        val enabled = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        val splitter = TextUtils.SimpleStringSplitter(':')
        splitter.setString(enabled)
        while (splitter.hasNext()) {
            if (splitter.next().equals(expected, ignoreCase = true)) {
                return true
            }
        }
        return false
    }
}
