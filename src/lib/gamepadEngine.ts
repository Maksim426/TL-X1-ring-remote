import type {
  AppProfile,
  CalibrationEntry,
  ExportBundle,
  GamepadBinding,
  GamepadControlId,
  RawSignalId,
  RingDevice,
  RingSlotId,
  ThemeSettings,
} from '../types/app.ts';
import {
  SCHEMA_VERSION,
  TLX1_SLOTS,
  createDefaultProfiles,
  isValidMac,
  normalizeMac,
} from './defaults.ts';
import {sanitizeProfile, sanitizeTheme} from './storage.ts';

export interface ActiveGamepadControl {
  active: boolean;
  sources: Array<{slot: RingSlotId; mac: string; rawSignal: RawSignalId}>;
}

export type GamepadActiveMap = Partial<Record<GamepadControlId, ActiveGamepadControl>>;

/**
 * Resolves all bindings for an incoming (mac, rawSignal) pair.
 * Because lookup matches BOTH mac and rawSignal, identical gestures from different
 * MAC addresses cleanly trigger DIFFERENT virtual gamepad controls.
 */
export function resolveGamepadTargets(
  bindings: GamepadBinding[],
  mac: string,
  rawSignal: RawSignalId,
  fallbackEnabled: boolean,
  ring2Connected: boolean,
  primaryMac: string,
): GamepadControlId[] {
  const norm = normalizeMac(mac);
  const matched = bindings.filter(
    (b) => normalizeMac(b.mac) === norm && b.rawSignal === rawSignal,
  );
  const out = new Set<GamepadControlId>();
  for (const b of matched) {
    out.add(b.control);
    if (b.combo) {
      for (const extra of b.combo) out.add(extra);
    }
  }
  // Pro fallback: when Ring 2 disconnects and single-ring fallback is enabled,
  // allow Ring 1's hold/camera secondary layer to mirror A/B minimally if unmapped.
  if (
    fallbackEnabled &&
    !ring2Connected &&
    norm === normalizeMac(primaryMac) &&
    rawSignal === 'hold'
  ) {
    out.add('btn_a');
  }
  return Array.from(out);
}

/**
 * Atomically updates all device, calibration, and binding references when a ring
 * reconnects with a changed MAC address.
 */
export function rebindRingMac(
  slot: RingSlotId,
  oldMac: string,
  newMac: string,
  rings: Record<RingSlotId, RingDevice>,
  calibrations: CalibrationEntry[],
  profiles: AppProfile[],
): {
  rings: Record<RingSlotId, RingDevice>;
  calibrations: CalibrationEntry[];
  profiles: AppProfile[];
} {
  const cleanOld = normalizeMac(oldMac);
  const cleanNew = normalizeMac(newMac);
  const nextRings: Record<RingSlotId, RingDevice> = {
    ...rings,
    [slot]: {
      ...rings[slot],
      mac: cleanNew,
      expectedMac: cleanNew,
      mismatchMac: null,
      connected: true,
      lastSeenAt: Date.now(),
    },
  };
  const nextCalibrations = calibrations.map((entry) =>
    entry.slot === slot || normalizeMac(entry.mac) === cleanOld
      ? {...entry, mac: cleanNew, recordedAt: Date.now()}
      : entry,
  );
  const nextProfiles = profiles.map((p) => ({
    ...p,
    gamepadBindings: p.gamepadBindings.map((b) =>
      normalizeMac(b.mac) === cleanOld ? {...b, mac: cleanNew} : b,
    ),
  }));
  return {rings: nextRings, calibrations: nextCalibrations, profiles: nextProfiles};
}

export function buildExportJson(bundle: Omit<ExportBundle, 'app' | 'schemaVersion' | 'exportedAt'>): string {
  const payload: ExportBundle = {
    app: 'WeaveNode Lab',
    schemaVersion: SCHEMA_VERSION,
    exportedAt: new Date().toISOString(),
    ...bundle,
  };
  return JSON.stringify(payload, null, 2);
}

export function parseImportJson(raw: string): {
  ok: true;
  bundle: Partial<{
    theme: ThemeSettings;
    profiles: AppProfile[];
    activeProfileId: string;
    calibrations: CalibrationEntry[];
  }>;
} | {ok: false; error: string} {
  try {
    const parsed = JSON.parse(raw) as Partial<ExportBundle>;
    if (!parsed || typeof parsed !== 'object') {
      return {ok: false, error: 'Файл JSON должен содержать объект конфигурации.'};
    }
    const defaults = createDefaultProfiles();
    const out: {
      theme?: ThemeSettings;
      profiles?: AppProfile[];
      activeProfileId?: string;
      calibrations?: CalibrationEntry[];
    } = {};

    if (parsed.theme) {
      out.theme = sanitizeTheme(parsed.theme);
    }
    if (Array.isArray(parsed.profiles) && parsed.profiles.length > 0) {
      out.profiles = parsed.profiles.map((p, i) =>
        sanitizeProfile(p, defaults[i] ?? defaults[0]),
      );
      out.activeProfileId =
        typeof parsed.activeProfileId === 'string' &&
        out.profiles.some((p) => p.id === parsed.activeProfileId)
          ? parsed.activeProfileId
          : out.profiles[0].id;
    }
    if (Array.isArray(parsed.calibrations)) {
      out.calibrations = parsed.calibrations.filter(
        (c): c is CalibrationEntry =>
          Boolean(
            c &&
              (c.slot === 'ring1' || c.slot === 'ring2') &&
              typeof c.mac === 'string' &&
              isValidMac(normalizeMac(c.mac)) &&
              typeof c.rawSignal === 'string',
          ),
      );
    }

    if (!out.theme && !out.profiles && !out.calibrations) {
      return {ok: false, error: 'В файле JSON не найдены тема, профили или калибровки.'};
    }
    return {ok: true, bundle: out};
  } catch (err) {
    return {
      ok: false,
      error: `Ошибка разбора JSON: ${err instanceof Error ? err.message : 'некорректный синтаксис'}`,
    };
  }
}

/**
 * Generates TOML config compatible with the repository's Linux, Windows, and Android TL-X1 apps.
 */
export function exportProfilesToToml(profiles: AppProfile[], activeProfileId: string): string {
  const active = profiles.find((p) => p.id === activeProfileId) ?? profiles[0];
  const lines: string[] = [
    '# Конфигурация 7-кнопочного пульта TL-X1 (WeaveNode Lab)',
    '# Совместимый формат для Linux, Windows и Android.',
    '',
    '[settings]',
    'mode_button = "KEY_NEXTSONG"',
    `hold_ms = ${Math.max(250, Math.min(3000, active.holdMs))}`,
    `hid_threshold = ${Math.max(5, Math.min(2000, active.threshold))}`,
    `hid_invert_x = ${active.invertX ? 'true' : 'false'}`,
    `hid_invert_y = ${active.invertY ? 'true' : 'false'}`,
    'scroll_invert = false',
    'notify = true',
    `default_mode = ${JSON.stringify(active.id)}`,
    '',
    '[keymap]',
  ];
  for (const s of TLX1_SLOTS) {
    lines.push(`${s.id} = ${JSON.stringify(s.evKey)}`);
  }
  lines.push('', '[buttons]');
  for (const s of TLX1_SLOTS) {
    lines.push(`${s.evKey} = ${JSON.stringify(s.label)}`);
  }
  for (const prof of profiles) {
    lines.push(
      '',
      '[[modes]]',
      `id = ${JSON.stringify(prof.id)}`,
      `name = ${JSON.stringify(prof.name)}`,
      'icon = "audio-headphones-symbolic"',
      '',
      '[modes.buttons]',
    );
    for (const s of TLX1_SLOTS) {
      lines.push(`${s.evKey} = ${JSON.stringify(prof.slotActions[s.id]?.tap || 'none')}`);
    }
  }
  return lines.join('\n') + '\n';
}

export function downloadTextFile(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], {type: `${mime};charset=utf-8`});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
