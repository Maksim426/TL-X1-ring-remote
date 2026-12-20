import type {
  AppProfile,
  CalibrationEntry,
  GamepadBinding,
  GamepadControlId,
  OverviewCardId,
  PersistedAppState,
  RawSignalId,
  RingDevice,
  RingSlotId,
  TabId,
  ThemePreset,
  ThemePresetId,
  ThemeSettings,
} from '../types/app.ts';

export const BOOSTY_URL = 'https://boosty.to/weavenode_lab/purchase/4221296?ssource=DIRECT&share=subscription_link';
export const PRO_PRICE_RUB = 20;
export const SCHEMA_VERSION = 2;

export const RELEASE_REPO_SLUG = 'Maksim426/TL-X1-ring-remote';
export const RELEASE_REPO_URL = `https://github.com/${RELEASE_REPO_SLUG}`;
export const RELEASES_PAGE_URL = `${RELEASE_REPO_URL}/releases`;
export const RELEASES_LATEST_URL = `${RELEASE_REPO_URL}/releases/latest`;
export const RELEASES_API_URL = `https://api.github.com/repos/${RELEASE_REPO_SLUG}/releases/latest`;

export const DEFAULT_TAB_ORDER: TabId[] = [
  'site',
  'overview',
  'calibration',
  'gamepad',
  'appearance',
  'pro',
];

export const DEFAULT_CARD_ORDER: OverviewCardId[] = [
  'devices',
  'profile',
  'pad',
  'support',
  'events',
];

export const TAB_LABELS: Record<TabId, string> = {
  site: 'Сайт',
  overview: 'Обзор',
  calibration: 'Калибровка',
  gamepad: 'Геймпад',
  appearance: 'Оформление',
  pro: 'Pro / Boosty',
};

export const CARD_LABELS: Record<OverviewCardId, string> = {
  devices: 'Подключение колец и MAC-защита',
  profile: 'Активный профиль и пороги',
  pad: 'Пульт TL-X1 (7 кнопок)',
  support: 'Поддержка проекта / Pro 20 ₽/мес',
  events: 'Журнал сигналов',
};

export const THEME_PRESETS: Record<ThemePresetId, ThemePreset> = {
  monochrome: {
    id: 'monochrome',
    name: 'Monochrome',
    description: 'Контрастный чёрно-белый',
    isDark: true,
    bg: '#0e0f11',
    surface: '#15171b',
    surfaceAlt: '#1d2026',
    border: '#2a2e36',
    borderStrong: '#3d434f',
    text: '#f2f4f7',
    muted: '#98a1ae',
    accent: '#f2f4f7',
    accentInk: '#0e0f11',
    defaultRadius: 10,
    defaultDensity: 'cozy',
    defaultBorderWidth: 1,
    bodyFont: 'sans',
  },
  oled: {
    id: 'oled',
    name: 'OLED Pitch',
    description: 'Глубокий чёрный экран',
    isDark: true,
    bg: '#000000',
    surface: '#0a0a0c',
    surfaceAlt: '#131316',
    border: '#1f2024',
    borderStrong: '#34363d',
    text: '#f8f9fa',
    muted: '#8f949e',
    accent: '#e2e8f0',
    accentInk: '#000000',
    defaultRadius: 12,
    defaultDensity: 'cozy',
    defaultBorderWidth: 1,
    bodyFont: 'sans',
  },
  paper: {
    id: 'paper',
    name: 'Paper / Light',
    description: 'Светлая контрастная бумага',
    isDark: false,
    bg: '#f5f4f0',
    surface: '#ffffff',
    surfaceAlt: '#eceae4',
    border: '#d6d3cb',
    borderStrong: '#b5b0a5',
    text: '#14161a',
    muted: '#575d68',
    accent: '#14161a',
    accentInk: '#f5f4f0',
    defaultRadius: 8,
    defaultDensity: 'cozy',
    defaultBorderWidth: 1,
    bodyFont: 'sans',
  },
  'high-contrast': {
    id: 'high-contrast',
    name: 'High Contrast',
    description: 'Максимум читаемости и чёткие рамки',
    isDark: true,
    bg: '#000000',
    surface: '#0d0d0d',
    surfaceAlt: '#1a1a1a',
    border: '#ffffff',
    borderStrong: '#ffff00',
    text: '#ffffff',
    muted: '#e5e5e5',
    accent: '#ffff00',
    accentInk: '#000000',
    defaultRadius: 4,
    defaultDensity: 'spacious',
    defaultBorderWidth: 2,
    bodyFont: 'sans',
  },
  terminal: {
    id: 'terminal',
    name: 'Compact Terminal',
    description: 'Моноширинная компактная консоль',
    isDark: true,
    bg: '#0b0f0d',
    surface: '#111814',
    surfaceAlt: '#18221c',
    border: '#25352b',
    borderStrong: '#385142',
    text: '#e6f4ea',
    muted: '#8ea896',
    accent: '#4ade80',
    accentInk: '#08120c',
    defaultRadius: 4,
    defaultDensity: 'compact',
    defaultBorderWidth: 1,
    bodyFont: 'mono',
  },
};

export const ACCENT_SWATCHES = [
  '#f2f4f7',
  '#4ade80',
  '#38bdf8',
  '#f59e0b',
  '#f43f5e',
  '#a78bfa',
  '#14161a',
  '#ffff00',
];

export const DEFAULT_THEME: ThemeSettings = {
  presetId: 'monochrome',
  radius: 10,
  density: 'cozy',
  fontSize: 14,
  accentColor: '#f2f4f7',
  showBorders: true,
  showHints: true,
  animations: true,
  liteMode: false,
  tabOrder: [...DEFAULT_TAB_ORDER],
  cardOrder: [...DEFAULT_CARD_ORDER],
};

export const RAW_SIGNALS: Array<{
  id: RawSignalId;
  label: string;
  shortLabel: string;
  rawCode: string;
  group: 'buttons' | 'gestures';
}> = [
  {id: 'btn_up', label: 'Кнопка ▲ (Вверх)', shortLabel: '▲ Вверх', rawCode: 'TLX1_UP', group: 'buttons'},
  {id: 'btn_down', label: 'Кнопка ▼ (Вниз)', shortLabel: '▼ Вниз', rawCode: 'TLX1_DOWN', group: 'buttons'},
  {id: 'btn_left', label: 'Кнопка ◄ (Влево)', shortLabel: '◄ Влево', rawCode: 'TLX1_LEFT', group: 'buttons'},
  {id: 'btn_right', label: 'Кнопка ► (Вправо)', shortLabel: '► Вправо', rawCode: 'TLX1_RIGHT', group: 'buttons'},
  {id: 'btn_center', label: 'Кнопка ♡ (Центр)', shortLabel: '♡ Центр', rawCode: 'TLX1_CENTER', group: 'buttons'},
  {id: 'btn_power', label: 'Кнопка ⏻ (Питание)', shortLabel: '⏻ Питание', rawCode: 'KEY_POWER', group: 'buttons'},
  {id: 'btn_camera', label: 'Кнопка CAM (Камера)', shortLabel: 'CAM Камера', rawCode: 'KEY_CAMERA', group: 'buttons'},
  {id: 'swipe_left', label: 'Свайп / импульс влево', shortLabel: 'Свайп ←', rawCode: 'SWIPE_LEFT', group: 'gestures'},
  {id: 'swipe_right', label: 'Свайп / импульс вправо', shortLabel: 'Свайп →', rawCode: 'SWIPE_RIGHT', group: 'gestures'},
  {id: 'swipe_up', label: 'Свайп / импульс вверх', shortLabel: 'Свайп ↑', rawCode: 'SWIPE_UP', group: 'gestures'},
  {id: 'swipe_down', label: 'Свайп / импульс вниз', shortLabel: 'Свайп ↓', rawCode: 'SWIPE_DOWN', group: 'gestures'},
  {id: 'click', label: 'Короткий клик', shortLabel: 'Клик', rawCode: 'CLICK', group: 'gestures'},
  {id: 'hold', label: 'Долгое удержание', shortLabel: 'Удержание', rawCode: 'HOLD', group: 'gestures'},
];

export const RAW_SIGNAL_MAP = Object.fromEntries(
  RAW_SIGNALS.map((s) => [s.id, s]),
) as Record<RawSignalId, (typeof RAW_SIGNALS)[number]>;

export const GAMEPAD_CONTROLS: Array<{
  id: GamepadControlId;
  label: string;
  short: string;
  group: 'dpad' | 'face' | 'shoulder' | 'system';
}> = [
  {id: 'dpad_up', label: 'D-Pad Вверх', short: '↑', group: 'dpad'},
  {id: 'dpad_down', label: 'D-Pad Вниз', short: '↓', group: 'dpad'},
  {id: 'dpad_left', label: 'D-Pad Влево', short: '←', group: 'dpad'},
  {id: 'dpad_right', label: 'D-Pad Вправо', short: '→', group: 'dpad'},
  {id: 'btn_a', label: 'Кнопка A (Крест)', short: 'A', group: 'face'},
  {id: 'btn_b', label: 'Кнопка B (Круг)', short: 'B', group: 'face'},
  {id: 'btn_x', label: 'Кнопка X (Квадрат)', short: 'X', group: 'face'},
  {id: 'btn_y', label: 'Кнопка Y (Треуг.)', short: 'Y', group: 'face'},
  {id: 'lb', label: 'Бампер LB', short: 'LB', group: 'shoulder'},
  {id: 'rb', label: 'Бампер RB', short: 'RB', group: 'shoulder'},
  {id: 'lt', label: 'Триггер LT', short: 'LT', group: 'shoulder'},
  {id: 'rt', label: 'Триггер RT', short: 'RT', group: 'shoulder'},
  {id: 'select', label: 'Select / Back', short: 'SEL', group: 'system'},
  {id: 'start', label: 'Start / Menu', short: 'STR', group: 'system'},
];

export const GAMEPAD_CONTROL_MAP = Object.fromEntries(
  GAMEPAD_CONTROLS.map((c) => [c.id, c]),
) as Record<GamepadControlId, (typeof GAMEPAD_CONTROLS)[number]>;

export const ACTION_OPTIONS: Array<{value: string; label: string}> = [
  {value: 'none', label: 'Ничего'},
  {value: 'volume_up', label: 'Громкость +'},
  {value: 'volume_down', label: 'Громкость −'},
  {value: 'volume_mute', label: 'Выключить звук (Mute)'},
  {value: 'media_play_pause', label: 'Медиа: Play / Pause'},
  {value: 'media_next', label: 'Медиа: След. трек'},
  {value: 'media_prev', label: 'Медиа: Пред. трек'},
  {value: 'key:KEY_UP', label: 'Клавиша ↑'},
  {value: 'key:KEY_DOWN', label: 'Клавиша ↓'},
  {value: 'key:KEY_LEFT', label: 'Клавиша ←'},
  {value: 'key:KEY_RIGHT', label: 'Клавиша →'},
  {value: 'key:KEY_ENTER', label: 'Клавиша Enter'},
  {value: 'key:KEY_ESC', label: 'Клавиша Esc'},
  {value: 'key:KEY_SPACE', label: 'Клавиша Space'},
  {value: 'scroll:up:3', label: 'Скролл вверх'},
  {value: 'scroll:down:3', label: 'Скролл вниз'},
  {value: 'window:next', label: 'Следующее окно'},
  {value: 'window:prev', label: 'Предыдущее окно'},
  {value: 'window:close', label: 'Закрыть окно'},
  {value: 'mode:next', label: 'Переключить режим →'},
  {value: 'mode:prev', label: '← Предыдущий режим'},
];

export const TLX1_SLOTS: Array<{
  id: 'up' | 'down' | 'left' | 'right' | 'center' | 'power' | 'camera';
  glyph: string;
  label: string;
  evKey: string;
  rawSignal: RawSignalId;
}> = [
  {id: 'up', glyph: '▲', label: 'Вверх', evKey: 'KEY_VOLUMEUP', rawSignal: 'btn_up'},
  {id: 'left', glyph: '◄', label: 'Влево', evKey: 'KEY_PREVIOUSSONG', rawSignal: 'btn_left'},
  {id: 'center', glyph: '♡', label: 'Центр (♡)', evKey: 'KEY_PLAYPAUSE', rawSignal: 'btn_center'},
  {id: 'right', glyph: '►', label: 'Вправо', evKey: 'KEY_NEXTSONG', rawSignal: 'btn_right'},
  {id: 'down', glyph: '▼', label: 'Вниз', evKey: 'KEY_VOLUMEDOWN', rawSignal: 'btn_down'},
  {id: 'power', glyph: '⏻', label: 'Питание', evKey: 'KEY_POWER', rawSignal: 'btn_power'},
  {id: 'camera', glyph: 'CAM', label: 'Камера', evKey: 'KEY_CAMERA', rawSignal: 'btn_camera'},
];

export const DEFAULT_RING_1_MAC = 'A4:C1:38:7A:10:01';
export const DEFAULT_RING_2_MAC = 'A4:C1:38:7A:20:02';

export function createDefaultRings(): Record<RingSlotId, RingDevice> {
  const now = Date.now();
  return {
    ring1: {
      slot: 'ring1',
      label: 'Кольцо №1 (Левая рука)',
      name: 'TL-X1 Left',
      mac: DEFAULT_RING_1_MAC,
      expectedMac: DEFAULT_RING_1_MAC,
      connected: true,
      battery: 88,
      lastSeenAt: now,
      mismatchMac: null,
    },
    ring2: {
      slot: 'ring2',
      label: 'Кольцо №2 (Правая рука)',
      name: 'TL-X1 Right',
      mac: DEFAULT_RING_2_MAC,
      expectedMac: DEFAULT_RING_2_MAC,
      connected: true,
      battery: 74,
      lastSeenAt: now,
      mismatchMac: null,
    },
  };
}

export function createDefaultGamepadBindings(
  mac1 = DEFAULT_RING_1_MAC,
  mac2 = DEFAULT_RING_2_MAC,
): GamepadBinding[] {
  return [
    // Ring 1 — left hand (D-Pad, LB, LT, Select)
    {id: 'r1-up', mac: mac1, rawSignal: 'btn_up', control: 'dpad_up', delayMs: 0},
    {id: 'r1-down', mac: mac1, rawSignal: 'btn_down', control: 'dpad_down', delayMs: 0},
    {id: 'r1-left', mac: mac1, rawSignal: 'btn_left', control: 'dpad_left', delayMs: 0},
    {id: 'r1-right', mac: mac1, rawSignal: 'btn_right', control: 'dpad_right', delayMs: 0},
    {id: 'r1-center', mac: mac1, rawSignal: 'btn_center', control: 'lb', delayMs: 0},
    {id: 'r1-power', mac: mac1, rawSignal: 'btn_power', control: 'select', delayMs: 0},
    {id: 'r1-cam', mac: mac1, rawSignal: 'btn_camera', control: 'lt', delayMs: 0},
    {id: 'r1-swipe-l', mac: mac1, rawSignal: 'swipe_left', control: 'dpad_left', delayMs: 0},
    {id: 'r1-swipe-r', mac: mac1, rawSignal: 'swipe_right', control: 'dpad_right', delayMs: 0},
    {id: 'r1-swipe-u', mac: mac1, rawSignal: 'swipe_up', control: 'dpad_up', delayMs: 0},
    {id: 'r1-swipe-d', mac: mac1, rawSignal: 'swipe_down', control: 'dpad_down', delayMs: 0},
    {id: 'r1-click', mac: mac1, rawSignal: 'click', control: 'lb', delayMs: 0},
    {id: 'r1-hold', mac: mac1, rawSignal: 'hold', control: 'lt', delayMs: 0},

    // Ring 2 — right hand (identical raw gestures route to DIFFERENT gamepad buttons!)
    {id: 'r2-up', mac: mac2, rawSignal: 'btn_up', control: 'btn_y', delayMs: 0},
    {id: 'r2-down', mac: mac2, rawSignal: 'btn_down', control: 'btn_a', delayMs: 0},
    {id: 'r2-left', mac: mac2, rawSignal: 'btn_left', control: 'btn_x', delayMs: 0},
    {id: 'r2-right', mac: mac2, rawSignal: 'btn_right', control: 'btn_b', delayMs: 0},
    {id: 'r2-center', mac: mac2, rawSignal: 'btn_center', control: 'rb', delayMs: 0},
    {id: 'r2-power', mac: mac2, rawSignal: 'btn_power', control: 'start', delayMs: 0},
    {id: 'r2-cam', mac: mac2, rawSignal: 'btn_camera', control: 'rt', delayMs: 0},
    {id: 'r2-swipe-l', mac: mac2, rawSignal: 'swipe_left', control: 'btn_x', delayMs: 0},
    {id: 'r2-swipe-r', mac: mac2, rawSignal: 'swipe_right', control: 'btn_b', delayMs: 0},
    {id: 'r2-swipe-u', mac: mac2, rawSignal: 'swipe_up', control: 'btn_y', delayMs: 0},
    {id: 'r2-swipe-d', mac: mac2, rawSignal: 'swipe_down', control: 'btn_a', delayMs: 0},
    {id: 'r2-click', mac: mac2, rawSignal: 'click', control: 'rb', delayMs: 0},
    {id: 'r2-hold', mac: mac2, rawSignal: 'hold', control: 'rt', combo: ['btn_a'], delayMs: 0},
  ];
}

export function createDefaultCalibrations(
  mac1 = DEFAULT_RING_1_MAC,
  mac2 = DEFAULT_RING_2_MAC,
): CalibrationEntry[] {
  const now = Date.now();
  return [
    ...RAW_SIGNALS.slice(0, 7).map((sig) => ({
      slot: 'ring1' as RingSlotId,
      mac: mac1,
      rawSignal: sig.id,
      recordedAt: now,
    })),
    ...RAW_SIGNALS.slice(0, 7).map((sig) => ({
      slot: 'ring2' as RingSlotId,
      mac: mac2,
      rawSignal: sig.id,
      recordedAt: now,
    })),
  ];
}

export function createDefaultProfiles(): AppProfile[] {
  return [
    {
      id: 'default-media',
      name: 'Базовый (Медиа)',
      description: 'Стандартный профиль для 1 кольца TL-X1',
      icon: 'media',
      holdMs: 650,
      debounceMs: 35,
      threshold: 50,
      deadZone: 12,
      invertX: false,
      invertY: false,
      singleRingFallback: true,
      slotActions: {
        up: {tap: 'volume_up', hold: 'scroll:up:3'},
        down: {tap: 'volume_down', hold: 'scroll:down:3'},
        left: {tap: 'media_prev', hold: 'mode:prev'},
        right: {tap: 'media_next', hold: 'mode:next'},
        center: {tap: 'media_play_pause', hold: 'volume_mute'},
        power: {tap: 'none', hold: 'mode:next'},
        camera: {tap: 'volume_mute', hold: 'key:KEY_ESC'},
      },
      gamepadBindings: createDefaultGamepadBindings(),
    },
    {
      id: 'arrows-reading',
      name: 'Стрелки и чтение',
      description: 'Мгновенные стрелки на клик, смена режима на удержание',
      icon: 'arrows',
      holdMs: 700,
      debounceMs: 30,
      threshold: 45,
      deadZone: 10,
      invertX: false,
      invertY: false,
      singleRingFallback: true,
      slotActions: {
        up: {tap: 'key:KEY_UP', hold: 'scroll:up:3'},
        down: {tap: 'key:KEY_DOWN', hold: 'scroll:down:3'},
        left: {tap: 'key:KEY_LEFT', hold: 'mode:prev'},
        right: {tap: 'key:KEY_RIGHT', hold: 'mode:next'},
        center: {tap: 'key:KEY_ENTER', hold: 'key:KEY_SPACE'},
        power: {tap: 'window:prev', hold: 'window:close'},
        camera: {tap: 'key:KEY_ESC', hold: 'mode:next'},
      },
      gamepadBindings: createDefaultGamepadBindings(),
    },
    {
      id: 'dual-platformer',
      name: 'Платформер (2 кольца)',
      description: 'Левое кольцо: D-Pad · Правое кольцо: A / B / X / Y + RB/RT',
      icon: 'gamepad',
      holdMs: 550,
      debounceMs: 25,
      threshold: 40,
      deadZone: 8,
      invertX: false,
      invertY: false,
      singleRingFallback: true,
      slotActions: {
        up: {tap: 'key:KEY_UP', hold: 'key:KEY_SPACE'},
        down: {tap: 'key:KEY_DOWN', hold: 'key:KEY_ENTER'},
        left: {tap: 'key:KEY_LEFT', hold: 'mode:prev'},
        right: {tap: 'key:KEY_RIGHT', hold: 'mode:next'},
        center: {tap: 'key:KEY_SPACE', hold: 'key:KEY_ENTER'},
        power: {tap: 'key:KEY_ESC', hold: 'mode:next'},
        camera: {tap: 'key:KEY_ENTER', hold: 'key:KEY_ESC'},
      },
      gamepadBindings: createDefaultGamepadBindings(),
    },
  ];
}

export function generateDeviceId(): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  const arr = new Uint8Array(12);
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    crypto.getRandomValues(arr);
  } else {
    for (let i = 0; i < arr.length; i += 1) {
      arr[i] = Math.floor(Math.random() * 256);
    }
  }
  const chunk = (start: number) =>
    Array.from(arr.slice(start, start + 4))
      .map((b) => alphabet[b % alphabet.length])
      .join('');
  return `WNL-DEV-${chunk(0)}-${chunk(4)}-${chunk(8)}`;
}

export function createInitialState(): PersistedAppState {
  const profiles = createDefaultProfiles();
  return {
    schemaVersion: SCHEMA_VERSION,
    theme: {...DEFAULT_THEME, tabOrder: [...DEFAULT_TAB_ORDER], cardOrder: [...DEFAULT_CARD_ORDER]},
    profiles,
    activeProfileId: profiles[0].id,
    rings: createDefaultRings(),
    calibrations: createDefaultCalibrations(),
    deviceId: generateDeviceId(),
    validationMode: 'server',
    entitlementEndpoint: '',
    lastGeneratedCode: undefined,
    offlineBindings: {},
    offlineActiveCode: undefined,
    rateLimit: {
      failures: 0,
      lockoutUntil: 0,
    },
  };
}

export function isValidMac(mac: string): boolean {
  return /^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$/.test(mac.trim());
}

export function normalizeMac(mac: string): string {
  const clean = mac.trim().toUpperCase().replace(/-/g, ':');
  if (/^[0-9A-F]{12}$/.test(clean)) {
    return clean.match(/.{2}/g)!.join(':');
  }
  return clean;
}
