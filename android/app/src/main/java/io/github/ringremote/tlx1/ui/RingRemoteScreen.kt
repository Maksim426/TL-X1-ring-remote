package io.github.ringremote.tlx1.ui

import android.content.Intent
import android.provider.Settings
import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import kotlinx.coroutines.delay
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.ringremote.tlx1.data.ConfigRepository
import io.github.ringremote.tlx1.model.RingMode
import io.github.ringremote.tlx1.model.actionPresets
import io.github.ringremote.tlx1.model.actionSummary
import io.github.ringremote.tlx1.model.physicalSlots
import io.github.ringremote.tlx1.service.DeviceStatus
import io.github.ringremote.tlx1.service.RingAccessibilityService
import io.github.ringremote.tlx1.service.RingForegroundService

@Composable
fun RingRemoteScreen(
    deviceStatus: DeviceStatus,
    onRequestBtPermission: () -> Unit,
    onRequestNotificationPermission: () -> Unit,
    onRequestIgnoreBatteryOptimization: () -> Unit,
    onExportToml: () -> Unit,
    onImportToml: () -> Unit,
    onRefreshStatus: () -> Unit
) {
    val context = LocalContext.current
    val fgRunning by RingForegroundService.isRunningFlow.collectAsState()
    val cfg by ConfigRepository.configFlow.collectAsState()
    val activeModeId by ConfigRepository.activeModeId.collectAsState()
    val lastEvent by ConfigRepository.lastEvent.collectAsState()
    val recentEvents by ConfigRepository.recentEvents.collectAsState()
    val learningCallback by ConfigRepository.learningCallback.collectAsState()

    LaunchedEffect(learningCallback) {
        while (learningCallback != null) {
            ConfigRepository.expireLearningIfNeeded()
            delay(400L)
        }
    }

    var selectedModeIdx by remember { mutableStateOf(0) }
    var selectedSlot by remember { mutableStateOf("up") }
    var tabIndex by remember { mutableStateOf(0) }
    var holdDraft by remember(cfg.settings.holdMs) { mutableStateOf(cfg.settings.holdMs.toFloat()) }

    val safeIdx = selectedModeIdx.coerceIn(0, (cfg.modes.size - 1).coerceAtLeast(0))
    val mode = cfg.modes[safeIdx]

    Scaffold(
        containerColor = RingBg
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Пульт TL-X1", fontSize = 24.sp, fontWeight = FontWeight.Bold, color = RingText)
                Text(
                    "Кнопочный Bluetooth-пульт TL-X1 (7 кнопок)",
                    fontSize = 13.sp,
                    color = RingMuted
                )
            }

            Surface(
                color = RingSurface,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, RingBorder),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    val btText = when {
                        !deviceStatus.bluetoothPermissionGranted -> "Нужно разрешение Bluetooth"
                        deviceStatus.pairedTlx1Devices.isEmpty() -> "TL-X1 не найден среди сопряжённых"
                        else -> "Сопряжено: ${deviceStatus.pairedTlx1Devices.joinToString(", ")}"
                    }
                    Text(btText, fontSize = 13.sp, color = RingText)
                    val svcText = when {
                        deviceStatus.accessibilityConnected -> "Служба перехвата: активна и работает"
                        deviceStatus.accessibilityEnabled -> "Служба включена, но остановлена системой — выключите и включите её заново"
                        else -> "Служба перехвата: выключена"
                    }
                    Text(
                        svcText,
                        fontSize = 13.sp,
                        color = if (deviceStatus.accessibilityConnected) RingText else RingMuted
                    )
                    val bgText = when {
                        cfg.settings.backgroundService && (fgRunning || deviceStatus.foregroundServiceRunning) ->
                            "Фоновый сервис: работает в фоне" +
                                if (deviceStatus.ignoringBatteryOptimizations) " · батарея без ограничений" else " · рекомендуется снять ограничение батареи"
                        cfg.settings.backgroundService ->
                            "Фоновый сервис: запускается..."
                        else ->
                            "Фоновый сервис: выключен (система может выгрузить приложение)"
                    }
                    Text(
                        bgText,
                        fontSize = 12.sp,
                        color = if (fgRunning || deviceStatus.foregroundServiceRunning) RingText else RingMuted
                    )
                    if (lastEvent.isNotBlank()) {
                        Text("Последнее событие: $lastEvent", fontSize = 12.sp, color = RingMuted)
                    }
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (!deviceStatus.accessibilityConnected) {
                            Button(
                                onClick = {
                                    context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                                },
                                colors = ButtonDefaults.buttonColors(containerColor = RingText, contentColor = RingBg)
                            ) {
                                Text(if (deviceStatus.accessibilityEnabled) "Открыть службу" else "Включить службу")
                            }
                        }
                        if (!deviceStatus.bluetoothPermissionGranted) {
                            OutlinedButton(onClick = onRequestBtPermission) {
                                Text("Разрешить BT")
                            }
                        }
                        if (!deviceStatus.notificationsGranted) {
                            OutlinedButton(onClick = onRequestNotificationPermission) {
                                Text("Уведомления")
                            }
                        }
                        if (!deviceStatus.ignoringBatteryOptimizations) {
                            OutlinedButton(onClick = onRequestIgnoreBatteryOptimization) {
                                Text("Без ограничений батареи")
                            }
                        }
                        TextButton(onClick = onRefreshStatus) {
                            Text("Обновить")
                        }
                    }
                }
            }

            // Переключатель вкладок: только 7 кнопок и настройки
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                listOf("Кнопки", "Настройки").forEachIndexed { idx, title ->
                    val selected = tabIndex == idx
                    Surface(
                        color = if (selected) RingText else RingSurface,
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, RingBorder),
                        modifier = Modifier
                            .weight(1f)
                            .clickable { tabIndex = idx }
                    ) {
                        Box(modifier = Modifier.padding(vertical = 10.dp), contentAlignment = Alignment.Center) {
                            Text(
                                title,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = if (selected) RingBg else RingText
                            )
                        }
                    }
                }
            }

            // Выбор режима
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                cfg.modes.forEachIndexed { idx, m ->
                    val selected = idx == safeIdx
                    val isActive = m.id == activeModeId
                    Surface(
                        color = if (selected) RingSurfaceAlt else RingSurface,
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, if (isActive) RingText else RingBorder),
                        modifier = Modifier.clickable { selectedModeIdx = idx }
                    ) {
                        Text(
                            if (isActive) "● ${m.name}" else m.name,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                            fontSize = 13.sp,
                            color = RingText,
                            maxLines = 1
                        )
                    }
                }
            }

            if (tabIndex == 0) {
                // Схема ровно 7 физических кнопок пульта TL-X1
                Surface(
                    color = RingSurface,
                    shape = RoundedCornerShape(16.dp),
                    border = BorderStroke(1.dp, RingBorder),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(18.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            Spacer(modifier = Modifier.size(82.dp))
                            PadButton(mode, cfg.keymap["up"] ?: "KEY_VOLUMEUP", "▲", selectedSlot == "up") { selectedSlot = "up" }
                            Spacer(modifier = Modifier.size(82.dp))
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            PadButton(mode, cfg.keymap["left"] ?: "KEY_PREVIOUSSONG", "◄", selectedSlot == "left") { selectedSlot = "left" }
                            PadButton(mode, cfg.keymap["center"] ?: "KEY_PLAYPAUSE", "♡", selectedSlot == "center") { selectedSlot = "center" }
                            PadButton(mode, cfg.keymap["right"] ?: "KEY_NEXTSONG", "►", selectedSlot == "right") { selectedSlot = "right" }
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            Spacer(modifier = Modifier.size(82.dp))
                            PadButton(mode, cfg.keymap["down"] ?: "KEY_VOLUMEDOWN", "▼", selectedSlot == "down") { selectedSlot = "down" }
                            Spacer(modifier = Modifier.size(82.dp))
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(48.dp)) {
                            PadButton(mode, cfg.keymap["power"] ?: "KEY_POWER", "⏻", selectedSlot == "power", pill = true) { selectedSlot = "power" }
                            PadButton(mode, cfg.keymap["camera"] ?: "KEY_CAMERA", "CAM", selectedSlot == "camera", pill = true) { selectedSlot = "camera" }
                        }

                        HorizontalDivider(color = RingBorder, modifier = Modifier.padding(vertical = 4.dp))

                        val evKey = cfg.keymap[selectedSlot] ?: "KEY_VOLUMEUP"
                        val slotTitle = physicalSlots.firstOrNull { it.slot == selectedSlot }?.label ?: selectedSlot
                        val currentAction = mode.buttons[evKey] ?: "none"

                        Text(
                            "Кнопка: $slotTitle ($evKey)",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = RingText,
                            modifier = Modifier.align(Alignment.Start)
                        )

                        ActionDropdown(
                            selectedRaw = currentAction,
                            onSelect = { newRaw ->
                                val targetModeId = mode.id
                                ConfigRepository.update(context) { latest ->
                                    val updatedModes = latest.modes.map { m ->
                                        if (m.id == targetModeId) {
                                            m.copy(buttons = m.buttons.toMutableMap().apply { put(evKey, newRaw) })
                                        } else m
                                    }
                                    latest.copy(modes = updatedModes)
                                }
                            }
                        )

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Button(
                                onClick = {
                                    ConfigRepository.setActiveMode(context, mode.id)
                                    RingForegroundService.refreshNotification(context)
                                },
                                colors = ButtonDefaults.buttonColors(containerColor = RingText, contentColor = RingBg),
                                modifier = Modifier.weight(1f)
                            ) {
                                Text("Активировать режим")
                            }
                            OutlinedButton(
                                onClick = {
                                    if (learningCallback != null) {
                                        ConfigRepository.cancelLearning()
                                    } else {
                                        val slotSnapshot = selectedSlot
                                        val slotLabel = slotTitle
                                        ConfigRepository.startLearning { learnedKey ->
                                            ConfigRepository.update(context) { latest ->
                                                val oldKey = latest.keymap[slotSnapshot]
                                                val updatedKm = latest.keymap.toMutableMap().apply { put(slotSnapshot, learnedKey) }
                                                val updatedBtns = latest.buttons.toMutableMap().apply { putIfAbsent(learnedKey, slotLabel) }
                                                val updatedModes = latest.modes.map { m ->
                                                    val mb = m.buttons.toMutableMap()
                                                    if (oldKey != null && (mb[learnedKey].isNullOrBlank() || mb[learnedKey] == "none")) {
                                                        mb[learnedKey] = mb[oldKey] ?: "none"
                                                    }
                                                    m.copy(buttons = mb)
                                                }
                                                val otherKeys = updatedKm.filterKeys { it != slotSnapshot }.values
                                                if (learnedKey in otherKeys) {
                                                    val dupSlot = updatedKm.entries.firstOrNull { it.key != slotSnapshot && it.value == learnedKey }?.key
                                                    val dupLabel = physicalSlots.firstOrNull { it.slot == dupSlot }?.label ?: dupSlot ?: ""
                                                    ConfigRepository.postEvent("Внимание: $learnedKey совпадает с «$dupLabel»")
                                                    Toast.makeText(
                                                        context,
                                                        "Одинаковый сигнал $learnedKey (как у «$dupLabel»)",
                                                        Toast.LENGTH_LONG
                                                    ).show()
                                                }
                                                val updatedSettings = if (oldKey != null && latest.settings.modeButton == oldKey && oldKey !in otherKeys) {
                                                    latest.settings.copy(modeButton = learnedKey)
                                                } else {
                                                    latest.settings
                                                }
                                                latest.copy(
                                                    settings = updatedSettings,
                                                    keymap = updatedKm,
                                                    buttons = updatedBtns,
                                                    modes = updatedModes
                                                )
                                            }
                                        }
                                    }
                                }
                            ) {
                                Text(if (learningCallback != null) "Отмена" else "С пульта")
                            }
                        }

                        OutlinedButton(
                            onClick = {
                                val ok = RingAccessibilityService.testAction(currentAction)
                                if (!ok) {
                                    Toast.makeText(
                                        context,
                                        "Сначала включите службу перехвата TL-X1",
                                        Toast.LENGTH_SHORT
                                    ).show()
                                }
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("Тест действия")
                        }

                        val dupGroups = cfg.keymap.entries
                            .groupBy({ it.value }, { physicalSlots.firstOrNull { p -> p.slot == it.key }?.label ?: it.key })
                            .filter { it.value.size > 1 }
                        if (dupGroups.isNotEmpty()) {
                            val summary = dupGroups.entries.joinToString("; ") { (k, names) -> "$k: ${names.joinToString(", ")}" }
                            Text(
                                "Внимание — несколько кнопок привязаны к одному сигналу ($summary). " +
                                    "Откройте вкладку «Настройки», чтобы посмотреть журнал сигналов.",
                                fontSize = 12.sp,
                                color = RingMuted,
                                modifier = Modifier.align(Alignment.Start)
                            )
                        }
                    }
                }
            } else {
                Surface(
                    color = RingSurface,
                    shape = RoundedCornerShape(16.dp),
                    border = BorderStroke(1.dp, RingBorder),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text("Настройки и обмен config.toml", fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = RingText)

                        Text("Удержание смены режима: ${holdDraft.toInt()} мс", fontSize = 13.sp, color = RingText)
                        Slider(
                            value = holdDraft,
                            onValueChange = { v -> holdDraft = v },
                            onValueChangeFinished = {
                                ConfigRepository.update(context) { latest ->
                                    latest.copy(settings = latest.settings.copy(holdMs = holdDraft.toInt()))
                                }
                            },
                            valueRange = 250f..3000f
                        )

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Уведомления о смене режима", color = RingText, fontSize = 14.sp)
                            Switch(
                                checked = cfg.settings.notify,
                                onCheckedChange = {
                                    ConfigRepository.update(context) { latest ->
                                        latest.copy(settings = latest.settings.copy(notify = it))
                                    }
                                }
                            )
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f).padding(end = 12.dp)) {
                                Text("Постоянная работа в фоне", color = RingText, fontSize = 14.sp)
                                Text(
                                    "Держит фоновый сервис и автозапуск после перезагрузки",
                                    color = RingMuted,
                                    fontSize = 11.sp
                                )
                            }
                            Switch(
                                checked = cfg.settings.backgroundService,
                                onCheckedChange = { enabled ->
                                    ConfigRepository.update(context) { latest ->
                                        latest.copy(settings = latest.settings.copy(backgroundService = enabled))
                                    }
                                    RingForegroundService.sync(context)
                                    onRefreshStatus()
                                }
                            )
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Инвертировать прокрутку (для кнопок со скроллом)", color = RingText, fontSize = 14.sp)
                            Switch(
                                checked = cfg.settings.scrollInvert,
                                onCheckedChange = {
                                    ConfigRepository.update(context) { latest ->
                                        latest.copy(settings = latest.settings.copy(scrollInvert = it))
                                    }
                                }
                            )
                        }

                        OutlinedTextField(
                            value = mode.name,
                            onValueChange = { newName ->
                                val targetModeId = mode.id
                                ConfigRepository.update(context) { latest ->
                                    val updatedModes = latest.modes.map { m ->
                                        if (m.id == targetModeId) m.copy(name = newName) else m
                                    }
                                    latest.copy(modes = updatedModes)
                                }
                            },
                            label = { Text("Название выбранного режима") },
                            modifier = Modifier.fillMaxWidth(),
                            singleLine = true
                        )

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            OutlinedButton(onClick = onImportToml, modifier = Modifier.weight(1f)) {
                                Text("Импорт .toml")
                            }
                            Button(
                                onClick = onExportToml,
                                colors = ButtonDefaults.buttonColors(containerColor = RingText, contentColor = RingBg),
                                modifier = Modifier.weight(1f)
                            ) {
                                Text("Экспорт .toml")
                            }
                        }

                        HorizontalDivider(color = RingBorder, modifier = Modifier.padding(vertical = 4.dp))
                        Text("Журнал сигналов (последние нажатия)", fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = RingText)
                        if (recentEvents.isEmpty()) {
                            Text(
                                "Пока пусто — нажмите кнопки на пульте при включённой службе перехвата.",
                                fontSize = 12.sp,
                                color = RingMuted
                            )
                        } else {
                            recentEvents.takeLast(10).reversed().forEach { line ->
                                Text(line, fontSize = 12.sp, color = RingMuted)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PadButton(
    mode: RingMode,
    evKey: String,
    glyph: String,
    selected: Boolean,
    pill: Boolean = false,
    onClick: () -> Unit
) {
    val shape = if (pill) RoundedCornerShape(22.dp) else CircleShape
    Surface(
        color = if (selected) RingText else RingSurfaceAlt,
        shape = shape,
        border = BorderStroke(1.dp, if (selected) RingText else RingBorder),
        modifier = Modifier
            .size(width = if (pill) 92.dp else 82.dp, height = if (pill) 58.dp else 82.dp)
            .clip(shape)
            .clickable(onClick = onClick)
    ) {
        Column(
            modifier = Modifier.padding(6.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                glyph,
                fontSize = if (pill) 15.sp else 18.sp,
                fontWeight = FontWeight.Bold,
                color = if (selected) RingBg else RingText
            )
            Text(
                actionSummary(mode.buttons[evKey] ?: "none"),
                fontSize = 10.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                color = if (selected) RingBg.copy(alpha = 0.78f) else RingMuted
            )
        }
    }
}

@Composable
private fun ActionDropdown(selectedRaw: String, onSelect: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val currentLabel = actionPresets.firstOrNull { it.raw == selectedRaw }?.label ?: actionSummary(selectedRaw)
    Box(modifier = Modifier.fillMaxWidth()) {
        Surface(
            color = RingSurfaceAlt,
            shape = RoundedCornerShape(10.dp),
            border = BorderStroke(1.dp, RingBorder),
            modifier = Modifier
                .fillMaxWidth()
                .clickable { expanded = true }
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(currentLabel, color = RingText, fontSize = 14.sp)
                Text("▾", color = RingMuted, fontSize = 14.sp)
            }
        }
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
            modifier = Modifier.background(RingSurface)
        ) {
            actionPresets.forEach { preset ->
                DropdownMenuItem(
                    text = { Text(preset.label, color = RingText) },
                    onClick = {
                        expanded = false
                        onSelect(preset.raw)
                    }
                )
            }
        }
    }
}
