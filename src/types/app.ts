export type ThemePresetId =
  | 'monochrome'
  | 'oled'
  | 'paper'
  | 'high-contrast'
  | 'terminal';

export type DensityMode = 'compact' | 'cozy' | 'spacious';

export type TabId = 'site' | 'overview' | 'calibration' | 'gamepad' | 'appearance' | 'pro';

export type OverviewCardId = 'devices' | 'profile' | 'pad' | 'events' | 'support';

export type RingSlotId = 'ring1' | 'ring2';

export type RawSignalId =
  | 'btn_up'
  | 'btn_down'
  | 'btn_left'
  | 'btn_right'
  | 'btn_center'
  | 'btn_power'
  | 'btn_camera'
  | 'swipe_left'
  | 'swipe_right'
  | 'swipe_up'
  | 'swipe_down'
  | 'click'
  | 'hold';

export type GamepadControlId =
  | 'dpad_up'
  | 'dpad_down'
  | 'dpad_left'
  | 'dpad_right'
  | 'btn_a'
  | 'btn_b'
  | 'btn_x'
  | 'btn_y'
  | 'lb'
  | 'rb'
  | 'lt'
  | 'rt'
  | 'start'
  | 'select';

export type EntitlementState =
  | 'free'
  | 'checking'
  | 'pro_active'
  | 'invalid'
  | 'bound_elsewhere'
  | 'error';

export type ValidationMode = 'server' | 'offline';

export interface ThemePreset {
  id: ThemePresetId;
  name: string;
  description: string;
  isDark: boolean;
  bg: string;
  surface: string;
  surfaceAlt: string;
  border: string;
  borderStrong: string;
  text: string;
  muted: string;
  accent: string;
  accentInk: string;
  defaultRadius: number;
  defaultDensity: DensityMode;
  defaultBorderWidth: number;
  bodyFont: 'sans' | 'mono';
}

export interface ThemeSettings {
  presetId: ThemePresetId;
  radius: number;
  density: DensityMode;
  fontSize: number;
  accentColor: string;
  showBorders: boolean;
  showHints: boolean;
  animations: boolean;
  liteMode: boolean;
  tabOrder: TabId[];
  cardOrder: OverviewCardId[];
}

export interface RingDevice {
  slot: RingSlotId;
  label: string;
  name: string;
  mac: string;
  connected: boolean;
  battery: number;
  lastSeenAt: number;
  expectedMac: string;
  mismatchMac: string | null;
}

export interface CalibrationEntry {
  slot: RingSlotId;
  mac: string;
  rawSignal: RawSignalId;
  recordedAt: number;
}

export interface GamepadBinding {
  id: string;
  mac: string;
  rawSignal: RawSignalId;
  control: GamepadControlId;
  combo?: GamepadControlId[];
  delayMs: number;
}

export interface TlX1ActionBinding {
  tap: string;
  hold: string;
}

export interface AppProfile {
  id: string;
  name: string;
  description: string;
  icon: 'media' | 'arrows' | 'gamepad' | 'windows' | 'code';
  holdMs: number;
  debounceMs: number;
  threshold: number;
  deadZone: number;
  invertX: boolean;
  invertY: boolean;
  singleRingFallback: boolean;
  slotActions: Record<
    'up' | 'down' | 'left' | 'right' | 'center' | 'power' | 'camera',
    TlX1ActionBinding
  >;
  gamepadBindings: GamepadBinding[];
}

export interface EntitlementSnapshot {
  state: EntitlementState;
  mode: ValidationMode;
  deviceId: string;
  boundDeviceId?: string;
  maskedCode?: string;
  expiresAt?: number | null;
  activationCount?: number;
  maxDevices?: number;
  message: string;
  offlineWarning?: boolean;
  retryAfterMs?: number;
  failedAttempts?: number;
  lockoutUntil?: number;
}

export interface ToastMessage {
  id: string;
  kind: 'info' | 'success' | 'warning' | 'error';
  title: string;
  detail?: string;
}

export interface EventLogEntry {
  id: string;
  ts: number;
  source: 'ring1' | 'ring2' | 'gamepad' | 'system';
  message: string;
  detail?: string;
}

export interface PersistedAppState {
  schemaVersion: number;
  theme: ThemeSettings;
  profiles: AppProfile[];
  activeProfileId: string;
  rings: Record<RingSlotId, RingDevice>;
  calibrations: CalibrationEntry[];
  deviceId: string;
  validationMode: ValidationMode;
  entitlementEndpoint?: string;
  lastGeneratedCode?: string;
  offlineBindings: Record<string, {deviceId: string; maskedCode: string; activatedAt: number}>;
  offlineActiveCode?: string;
  rateLimit: {
    failures: number;
    lockoutUntil: number;
  };
}

export interface ExportBundle {
  app: 'WeaveNode Lab';
  schemaVersion: number;
  exportedAt: string;
  kind: 'full' | 'theme' | 'profile';
  theme?: ThemeSettings;
  profiles?: AppProfile[];
  activeProfileId?: string;
  calibrations?: CalibrationEntry[];
}
