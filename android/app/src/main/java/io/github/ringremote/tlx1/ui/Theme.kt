package io.github.ringremote.tlx1.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val RingBg = Color(0xFF111214)
val RingSurface = Color(0xFF1A1C20)
val RingSurfaceAlt = Color(0xFF24272C)
val RingBorder = Color(0xFF32363D)
val RingText = Color(0xFFF2F4F7)
val RingMuted = Color(0xFF9AA2AE)

private val DarkPalette = darkColorScheme(
    primary = RingText,
    onPrimary = RingBg,
    background = RingBg,
    onBackground = RingText,
    surface = RingSurface,
    onSurface = RingText,
    surfaceVariant = RingSurfaceAlt,
    onSurfaceVariant = RingMuted,
    outline = RingBorder
)

@Composable
fun Tlx1Theme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DarkPalette,
        content = content
    )
}
