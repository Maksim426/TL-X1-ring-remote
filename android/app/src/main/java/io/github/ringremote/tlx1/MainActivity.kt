package io.github.ringremote.tlx1

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.mutableStateOf
import io.github.ringremote.tlx1.data.ConfigRepository
import io.github.ringremote.tlx1.service.BluetoothMonitor
import io.github.ringremote.tlx1.service.DeviceStatus
import io.github.ringremote.tlx1.service.RingForegroundService
import io.github.ringremote.tlx1.ui.RingRemoteScreen
import io.github.ringremote.tlx1.ui.Tlx1Theme

class MainActivity : ComponentActivity() {
    private val statusState = mutableStateOf(DeviceStatus(false, emptyList(), false))

    private val btPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { refreshStatus() }

    private val notifPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        RingForegroundService.sync(this)
        refreshStatus()
    }

    private val exportLauncher = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/toml")
    ) { uri ->
        if (uri != null) {
            runCatching {
                contentResolver.openOutputStream(uri)?.use { out ->
                    out.write(ConfigRepository.exportToml().toByteArray(Charsets.UTF_8))
                }
                Toast.makeText(this, "config.toml экспортирован", Toast.LENGTH_SHORT).show()
            }.onFailure {
                Toast.makeText(this, "Ошибка экспорта: ${it.message}", Toast.LENGTH_LONG).show()
            }
        }
    }

    private val importLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            runCatching {
                val raw = contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.readText() ?: ""
                require(raw.isNotBlank()) { "Пустой файл" }
                ConfigRepository.importToml(this, raw)
                RingForegroundService.sync(this)
                Toast.makeText(this, "config.toml импортирован", Toast.LENGTH_SHORT).show()
            }.onFailure {
                Toast.makeText(this, "Ошибка импорта: ${it.message}", Toast.LENGTH_LONG).show()
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ConfigRepository.ensureLoaded(this)
        RingForegroundService.sync(this)
        refreshStatus()

        setContent {
            Tlx1Theme {
                RingRemoteScreen(
                    deviceStatus = statusState.value,
                    onRequestBtPermission = {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                            btPermLauncher.launch(Manifest.permission.BLUETOOTH_CONNECT)
                        }
                    },
                    onRequestNotificationPermission = {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                            notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                        }
                    },
                    onRequestIgnoreBatteryOptimization = { requestBatteryExemption() },
                    onExportToml = { exportLauncher.launch("ring-remote.toml") },
                    onImportToml = { importLauncher.launch(arrayOf("*/*")) },
                    onRefreshStatus = {
                        RingForegroundService.sync(this)
                        refreshStatus()
                    }
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        RingForegroundService.sync(this)
        refreshStatus()
    }

    @SuppressLint("BatteryLife")
    private fun requestBatteryExemption() {
        runCatching {
            startActivity(
                Intent(
                    Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                    Uri.parse("package:$packageName")
                )
            )
        }.onFailure {
            runCatching {
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            }.onFailure {
                Toast.makeText(this, "Откройте настройки батареи для «Пульт TL-X1»", Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun refreshStatus() {
        statusState.value = BluetoothMonitor.getStatus(this)
    }
}
