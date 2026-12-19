package io.github.ringremote.tlx1

import android.Manifest
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.mutableStateOf
import io.github.ringremote.tlx1.data.ConfigRepository
import io.github.ringremote.tlx1.service.BluetoothMonitor
import io.github.ringremote.tlx1.service.DeviceStatus
import io.github.ringremote.tlx1.ui.RingRemoteScreen
import io.github.ringremote.tlx1.ui.Tlx1Theme

class MainActivity : ComponentActivity() {
    private val statusState = mutableStateOf(DeviceStatus(false, emptyList(), false))

    private val btPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { refreshStatus() }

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
                Toast.makeText(this, "config.toml импортирован", Toast.LENGTH_SHORT).show()
            }.onFailure {
                Toast.makeText(this, "Ошибка импорта: ${it.message}", Toast.LENGTH_LONG).show()
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ConfigRepository.ensureLoaded(this)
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
                    onExportToml = { exportLauncher.launch("ring-remote.toml") },
                    onImportToml = { importLauncher.launch(arrayOf("*/*")) },
                    onRefreshStatus = { refreshStatus() }
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        refreshStatus()
    }

    private fun refreshStatus() {
        statusState.value = BluetoothMonitor.getStatus(this)
    }
}
