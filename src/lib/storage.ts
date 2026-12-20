import type {
  AppProfile,
  DensityMode,
  OverviewCardId,
  PersistedAppState,
  TabId,
  ThemePresetId,
  ThemeSettings,
} from '../types/app.ts';
import {
  DEFAULT_CARD_ORDER,
  DEFAULT_TAB_ORDER,
  DEFAULT_THEME,
  SCHEMA_VERSION,
  THEME_PRESETS,
  createDefaultCalibrations,
  createDefaultProfiles,
  createDefaultRings,
  createInitialState,
  generateDeviceId,
} from './defaults.ts';

const STORAGE_KEY = 'weavenode_tlx1_state_v2';
const BACKUP_KEY = 'weavenode_tlx1_corrupt_backup';

const VALID_PRESETS = new Set<ThemePresetId>(
  Object.keys(THEME_PRESETS) as ThemePresetId[],
);
const VALID_DENSITIES = new Set<DensityMode>(['compact', 'cozy', 'spacious']);
const VALID_TABS = new Set<TabId>(DEFAULT_TAB_ORDER);
const VALID_CARDS = new Set<OverviewCardId>(DEFAULT_CARD_ORDER);

function dedupeOrder<T extends string>(raw: unknown, allowed: Set<T>, fallback: T[]): T[] {
  const out: T[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (typeof item === 'string' && allowed.has(item as T) && !out.includes(item as T)) {
        out.push(item as T);
      }
    }
  }
  for (const item of fallback) {
    if (!out.includes(item)) out.push(item);
  }
  return out;
}

export function sanitizeTheme(raw: unknown): ThemeSettings {
  const src = (raw && typeof raw === 'object' ? raw : {}) as Partial<ThemeSettings>;
  const presetId =
    typeof src.presetId === 'string' && VALID_PRESETS.has(src.presetId as ThemePresetId)
      ? (src.presetId as ThemePresetId)
      : DEFAULT_THEME.presetId;
  const preset = THEME_PRESETS[presetId];
  const radius =
    typeof src.radius === 'number' && Number.isFinite(src.radius)
      ? Math.max(0, Math.min(22, Math.round(src.radius)))
      : preset.defaultRadius;
  const density =
    typeof src.density === 'string' && VALID_DENSITIES.has(src.density as DensityMode)
      ? (src.density as DensityMode)
      : preset.defaultDensity;
  const fontSize =
    typeof src.fontSize === 'number' && Number.isFinite(src.fontSize)
      ? Math.max(12, Math.min(17, Math.round(src.fontSize)))
      : DEFAULT_THEME.fontSize;
  const accentColor =
    typeof src.accentColor === 'string' && /^#[0-9a-fA-F]{6}$/.test(src.accentColor)
      ? src.accentColor
      : preset.accent;

  return {
    presetId,
    radius,
    density,
    fontSize,
    accentColor,
    showBorders: typeof src.showBorders === 'boolean' ? src.showBorders : true,
    showHints: typeof src.showHints === 'boolean' ? src.showHints : true,
    animations: typeof src.animations === 'boolean' ? src.animations : true,
    liteMode: typeof src.liteMode === 'boolean' ? src.liteMode : false,
    tabOrder: dedupeOrder(src.tabOrder, VALID_TABS, DEFAULT_TAB_ORDER),
    cardOrder: dedupeOrder(src.cardOrder, VALID_CARDS, DEFAULT_CARD_ORDER),
  };
}

export function sanitizeProfile(raw: unknown, fallback: AppProfile): AppProfile {
  if (!raw || typeof raw !== 'object') return fallback;
  const src = raw as Partial<AppProfile>;
  const clamp = (val: unknown, min: number, max: number, def: number) =>
    typeof val === 'number' && Number.isFinite(val)
      ? Math.max(min, Math.min(max, Math.round(val)))
      : def;

  const slotActions = {...fallback.slotActions};
  if (src.slotActions && typeof src.slotActions === 'object') {
    for (const slot of Object.keys(slotActions) as Array<keyof typeof slotActions>) {
      const candidate = src.slotActions[slot];
      if (candidate && typeof candidate === 'object') {
        slotActions[slot] = {
          tap: typeof candidate.tap === 'string' ? candidate.tap : slotActions[slot].tap,
          hold: typeof candidate.hold === 'string' ? candidate.hold : slotActions[slot].hold,
        };
      }
    }
  }

  return {
    id: typeof src.id === 'string' && src.id.trim() ? src.id.trim() : fallback.id,
    name: typeof src.name === 'string' && src.name.trim() ? src.name.trim().slice(0, 48) : fallback.name,
    description:
      typeof src.description === 'string'
        ? src.description.slice(0, 120)
        : fallback.description,
    icon:
      src.icon && ['media', 'arrows', 'gamepad', 'windows', 'code'].includes(src.icon)
        ? src.icon
        : fallback.icon,
    holdMs: clamp(src.holdMs, 250, 3000, fallback.holdMs),
    debounceMs: clamp(src.debounceMs, 0, 250, fallback.debounceMs),
    threshold: clamp(src.threshold, 5, 200, fallback.threshold),
    deadZone: clamp(src.deadZone, 0, 60, fallback.deadZone),
    invertX: typeof src.invertX === 'boolean' ? src.invertX : fallback.invertX,
    invertY: typeof src.invertY === 'boolean' ? src.invertY : fallback.invertY,
    singleRingFallback:
      typeof src.singleRingFallback === 'boolean'
        ? src.singleRingFallback
        : fallback.singleRingFallback,
    slotActions,
    gamepadBindings: Array.isArray(src.gamepadBindings)
      ? src.gamepadBindings.filter(
          (b): b is AppProfile['gamepadBindings'][number] =>
            Boolean(b && typeof b.id === 'string' && typeof b.mac === 'string' && typeof b.rawSignal === 'string' && typeof b.control === 'string'),
        )
      : fallback.gamepadBindings,
  };
}

export function loadPersistedState(): {state: PersistedAppState; warning: string | null} {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return {state: createInitialState(), warning: null};
    }
    const parsed = JSON.parse(raw) as Partial<PersistedAppState>;
    const defaults = createInitialState();
    const defaultProfiles = createDefaultProfiles();
    const profiles =
      Array.isArray(parsed.profiles) && parsed.profiles.length > 0
        ? parsed.profiles.map((p, i) =>
            sanitizeProfile(p, defaultProfiles[i] ?? defaultProfiles[0]),
          )
        : defaults.profiles;

    const activeProfileId = profiles.some((p) => p.id === parsed.activeProfileId)
      ? (parsed.activeProfileId as string)
      : profiles[0].id;

    const defaultRings = createDefaultRings();
    const rings = {
      ring1: {...defaultRings.ring1, ...(parsed.rings?.ring1 ?? {})},
      ring2: {...defaultRings.ring2, ...(parsed.rings?.ring2 ?? {})},
    };

    const deviceId =
      typeof parsed.deviceId === 'string' &&
      /^WNL-DEV-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/.test(parsed.deviceId)
        ? parsed.deviceId
        : generateDeviceId();

    return {
      state: {
        schemaVersion: SCHEMA_VERSION,
        theme: sanitizeTheme(parsed.theme),
        profiles,
        activeProfileId,
        rings,
        calibrations: Array.isArray(parsed.calibrations)
          ? parsed.calibrations
          : createDefaultCalibrations(rings.ring1.mac, rings.ring2.mac),
        deviceId,
        validationMode: parsed.validationMode === 'offline' ? 'offline' : 'server',
        entitlementEndpoint:
          typeof parsed.entitlementEndpoint === 'string' &&
          (parsed.entitlementEndpoint === '' ||
            parsed.entitlementEndpoint.startsWith('/') ||
            /^https?:\/\//i.test(parsed.entitlementEndpoint))
            ? parsed.entitlementEndpoint.trim().slice(0, 200)
            : '',
        lastGeneratedCode:
          typeof parsed.lastGeneratedCode === 'string' && parsed.lastGeneratedCode.length <= 40
            ? parsed.lastGeneratedCode
            : undefined,
        offlineBindings:
          parsed.offlineBindings && typeof parsed.offlineBindings === 'object'
            ? parsed.offlineBindings
            : {},
        offlineActiveCode:
          typeof parsed.offlineActiveCode === 'string' ? parsed.offlineActiveCode : undefined,
        rateLimit: {
          failures:
            typeof parsed.rateLimit?.failures === 'number' ? parsed.rateLimit.failures : 0,
          lockoutUntil:
            typeof parsed.rateLimit?.lockoutUntil === 'number'
              ? parsed.rateLimit.lockoutUntil
              : 0,
        },
      },
      warning: null,
    };
  } catch (err) {
    try {
      const broken = localStorage.getItem(STORAGE_KEY);
      if (broken) localStorage.setItem(BACKUP_KEY, broken);
    } catch {
      // ignore storage backup failures
    }
    return {
      state: createInitialState(),
      warning: `Локальные настройки были повреждены и безопасно сброшены (${err instanceof Error ? err.message : 'ошибка чтения'}).`,
    };
  }
}

export function savePersistedState(state: PersistedAppState): {ok: boolean; error?: string} {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    return {ok: true};
  } catch (err) {
    return {
      ok: false,
      error:
        err instanceof Error
          ? `Не удалось сохранить настройки: ${err.message}`
          : 'Не удалось сохранить настройки в браузере.',
    };
  }
}

export function applyThemeToDocument(theme: ThemeSettings): void {
  const preset = THEME_PRESETS[theme.presetId] ?? THEME_PRESETS.monochrome;
  const root = document.documentElement;
  root.classList.toggle('dark', preset.isDark);
  root.dataset.themePreset = preset.id;
  root.dataset.density = theme.density;
  root.dataset.animations = theme.animations ? 'on' : 'off';
  root.style.setProperty('--wn-bg', preset.bg);
  root.style.setProperty('--wn-surface', preset.surface);
  root.style.setProperty('--wn-surface-alt', preset.surfaceAlt);
  root.style.setProperty('--wn-border', theme.showBorders ? preset.border : 'transparent');
  root.style.setProperty('--wn-border-strong', theme.showBorders ? preset.borderStrong : preset.border);
  root.style.setProperty('--wn-text', preset.text);
  root.style.setProperty('--wn-muted', preset.muted);
  root.style.setProperty('--wn-accent', theme.accentColor || preset.accent);
  // Compute contrasting ink for accent buttons
  const hex = (theme.accentColor || preset.accent).replace('#', '');
  const r = parseInt(hex.slice(0, 2), 16) || 0;
  const g = parseInt(hex.slice(2, 4), 16) || 0;
  const b = parseInt(hex.slice(4, 6), 16) || 0;
  const luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  root.style.setProperty('--wn-accent-ink', luma > 0.58 ? '#0e0f11' : '#f8fafc');
  root.style.setProperty('--wn-radius', `${theme.radius}px`);
  root.style.setProperty('--wn-radius-sm', `${Math.max(2, Math.round(theme.radius * 0.65))}px`);
  root.style.setProperty('--wn-font-size', `${theme.fontSize}px`);
  root.style.setProperty(
    '--wn-border-width',
    theme.showBorders ? `${preset.defaultBorderWidth}px` : '0px',
  );
  root.style.setProperty(
    '--wn-body-font',
    preset.bodyFont === 'mono'
      ? '"JetBrains Mono", ui-monospace, monospace'
      : '"Manrope", system-ui, sans-serif',
  );
}
