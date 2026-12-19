export type TouchMode = 'scroll' | 'gestures' | 'off';

export interface RingSettings {
  mode_button: string;
  hold_ms: number;
  scroll_sensitivity: number;
  scroll_invert: boolean;
  scroll_focused: boolean;
  touch_invert_x: boolean;
  touch_invert_y: boolean;
  notify: boolean;
  default_mode: string;
}

export interface RingMode {
  id: string;
  name: string;
  icon: string;
  touch: TouchMode;
  buttons: Record<string, string>;
  gestures: Record<string, string>;
}

export interface RingConfig {
  settings: RingSettings;
  keymap: Record<string, string>;
  buttons: Record<string, string>;
  modes: RingMode[];
}

export interface PhysicalSlot {
  slot: string;
  glyph: string;
  label: string;
  row: number;
  col: number;
  defaultKey: string;
}

export interface ActionPreset {
  id: string;
  label: string;
  kind: 'none' | 'command' | 'app' | 'url' | 'key' | 'scroll_amount' | 'workspace_num' | 'mode_id' | 'text' | 'raw';
}

export const PHYSICAL_SLOTS: PhysicalSlot[] = [
  { slot: 'up', glyph: '▲', label: 'Вверх', row: 0, col: 1, defaultKey: 'KEY_VOLUMEUP' },
  { slot: 'left', glyph: '◄', label: 'Влево', row: 1, col: 0, defaultKey: 'KEY_PREVIOUSSONG' },
  { slot: 'center', glyph: '●', label: 'Центр', row: 1, col: 1, defaultKey: 'KEY_PLAYPAUSE' },
  { slot: 'right', glyph: '►', label: 'Вправо', row: 1, col: 2, defaultKey: 'KEY_NEXTSONG' },
  { slot: 'down', glyph: '▼', label: 'Вниз', row: 2, col: 1, defaultKey: 'KEY_VOLUMEDOWN' },
  { slot: 'power', glyph: 'PWR', label: 'Питание', row: 3, col: 0, defaultKey: 'KEY_POWER' },
  { slot: 'camera', glyph: 'CAM', label: 'Камера', row: 3, col: 2, defaultKey: 'KEY_CAMERA' },
];

export const DEFAULT_KEYMAP: Record<string, string> = Object.fromEntries(
  PHYSICAL_SLOTS.map((s) => [s.slot, s.defaultKey])
);

export const BUTTON_LABELS: Record<string, string> = {
  KEY_VOLUMEUP: 'Вверх',
  KEY_VOLUMEDOWN: 'Вниз',
  KEY_PREVIOUSSONG: 'Влево',
  KEY_NEXTSONG: 'Вправо',
  KEY_PLAYPAUSE: 'Центр',
  KEY_POWER: 'Питание',
  KEY_CAMERA: 'Камера',
  KEY_MUTE: 'Mute',
  KEY_HOMEPAGE: 'Домой',
  KEY_BACK: 'Назад',
  KEY_MENU: 'Меню',
  KEY_WWW: 'Браузер',
  KEY_ENTER: 'Enter',
  KEY_ZOOMIN: 'Зум +',
  KEY_ZOOMOUT: 'Зум −',
};

export const GESTURES: Array<{ key: string; label: string }> = [
  { key: 'tap', label: 'Тап по поверхности' },
  { key: 'double_tap', label: 'Двойной тап' },
  { key: 'hold', label: 'Удержание поверхности' },
  { key: 'swipe_up', label: 'Свайп вверх' },
  { key: 'swipe_down', label: 'Свайп вниз' },
  { key: 'swipe_left', label: 'Свайп влево' },
  { key: 'swipe_right', label: 'Свайп вправо' },
];

export const TOUCH_MODES: Array<{ id: TouchMode; label: string }> = [
  { id: 'scroll', label: 'Скролл (как тачпад)' },
  { id: 'gestures', label: 'Жесты (свайпы → действия)' },
  { id: 'off', label: 'Выключена' },
];

export const ACTION_PRESETS: ActionPreset[] = [
  { id: 'none', label: 'Ничего', kind: 'none' },
  { id: 'exec', label: 'Своя команда (exec:)', kind: 'command' },
  { id: 'app', label: 'Открыть приложение (app:)', kind: 'app' },
  { id: 'url', label: 'Открыть сайт (url:)', kind: 'url' },
  { id: 'key', label: 'Клавиша / сочетание (key:)', kind: 'key' },
  { id: 'volume_up', label: 'Громкость +', kind: 'none' },
  { id: 'volume_down', label: 'Громкость −', kind: 'none' },
  { id: 'volume_mute', label: 'Mute', kind: 'none' },
  { id: 'media_play_pause', label: 'Медиа: Пауза / Play', kind: 'none' },
  { id: 'media_next', label: 'Медиа: След. трек', kind: 'none' },
  { id: 'media_prev', label: 'Медиа: Пред. трек', kind: 'none' },
  { id: 'media_stop', label: 'Медиа: Стоп', kind: 'none' },
  { id: 'brightness_up', label: 'Яркость +', kind: 'none' },
  { id: 'brightness_down', label: 'Яркость −', kind: 'none' },
  { id: 'scroll_up', label: 'Скролл вверх', kind: 'scroll_amount' },
  { id: 'scroll_down', label: 'Скролл вниз', kind: 'scroll_amount' },
  { id: 'scroll_left', label: 'Скролл влево', kind: 'scroll_amount' },
  { id: 'scroll_right', label: 'Скролл вправо', kind: 'scroll_amount' },
  { id: 'click_left', label: 'Клик: левый', kind: 'none' },
  { id: 'click_right', label: 'Клик: правый', kind: 'none' },
  { id: 'click_middle', label: 'Клик: средний', kind: 'none' },
  { id: 'workspace_next', label: 'Стол: следующий', kind: 'none' },
  { id: 'workspace_prev', label: 'Стол: предыдущий', kind: 'none' },
  { id: 'workspace_num', label: 'Стол: номер', kind: 'workspace_num' },
  { id: 'window_next', label: 'Окно: следующее', kind: 'none' },
  { id: 'window_prev', label: 'Окно: предыдущее', kind: 'none' },
  { id: 'window_close', label: 'Окно: закрыть', kind: 'none' },
  { id: 'window_fullscreen', label: 'Окно: на весь экран', kind: 'none' },
  { id: 'window_float', label: 'Окно: плавающее', kind: 'none' },
  { id: 'launcher', label: 'Лаунчер / Пуск', kind: 'none' },
  { id: 'dashboard', label: 'Дашборд / Обзор', kind: 'none' },
  { id: 'session', label: 'Меню сессии / Блокировка', kind: 'none' },
  { id: 'mode_next', label: 'Режим: следующий', kind: 'none' },
  { id: 'mode_prev', label: 'Режим: предыдущий', kind: 'none' },
  { id: 'mode_set', label: 'Режим: выбрать', kind: 'mode_id' },
  { id: 'text', label: 'Ввести текст (text:)', kind: 'text' },
  { id: 'raw', label: 'Сырое действие', kind: 'raw' },
];

const SIMPLE_TO_RAW: Record<string, string> = {
  none: 'none',
  volume_up: 'volume_up',
  volume_down: 'volume_down',
  volume_mute: 'volume_mute',
  media_play_pause: 'media_play_pause',
  media_next: 'media_next',
  media_prev: 'media_prev',
  media_stop: 'media_stop',
  brightness_up: 'brightness_up',
  brightness_down: 'brightness_down',
  click_left: 'click:left',
  click_right: 'click:right',
  click_middle: 'click:middle',
  workspace_next: 'workspace:next',
  workspace_prev: 'workspace:prev',
  window_next: 'window:next',
  window_prev: 'window:prev',
  window_close: 'window:close',
  window_fullscreen: 'window:fullscreen',
  window_float: 'window:float',
  launcher: 'drawer:toggle:launcher',
  dashboard: 'drawer:toggle:dashboard',
  session: 'drawer:toggle:session',
  mode_next: 'mode:next',
  mode_prev: 'mode:prev',
};

const RAW_TO_SIMPLE: Record<string, string> = Object.fromEntries(
  Object.entries(SIMPLE_TO_RAW).map(([k, v]) => [v, k])
);

export function parseAction(action: string): { preset: string; param: string } {
  const s = (action || 'none').trim();
  if (!s || s === 'none') return { preset: 'none', param: '' };
  if (s in RAW_TO_SIMPLE) return { preset: RAW_TO_SIMPLE[s], param: '' };
  const idx = s.indexOf(':');
  if (idx === -1) return { preset: 'raw', param: s };
  const head = s.slice(0, idx);
  const rest = s.slice(idx + 1);
  if (head === 'scroll') {
    const [dir, amount] = rest.split(':');
    if (['up', 'down', 'left', 'right'].includes(dir)) {
      return { preset: `scroll_${dir}`, param: String(Math.max(1, Math.min(50, Number(amount) || 3))) };
    }
    return { preset: 'raw', param: s };
  }
  if (head === 'workspace' && /^\d+$/.test(rest)) {
    return { preset: 'workspace_num', param: rest };
  }
  if (head === 'mode' && rest.startsWith('set:')) {
    return { preset: 'mode_set', param: rest.slice(4) };
  }
  if (['exec', 'app', 'url', 'key', 'text'].includes(head)) {
    return { preset: head, param: rest };
  }
  return { preset: 'raw', param: s };
}

export function buildAction(preset: string, param: string): string {
  if (preset in SIMPLE_TO_RAW) return SIMPLE_TO_RAW[preset];
  if (preset.startsWith('scroll_')) {
    const dir = preset.slice(7);
    const n = Math.max(1, Math.min(50, parseInt(param, 10) || 3));
    return `scroll:${dir}:${n}`;
  }
  if (preset === 'workspace_num') {
    const n = Math.max(1, parseInt(param, 10) || 1);
    return `workspace:${n}`;
  }
  if (preset === 'mode_set') {
    return param.trim() ? `mode:set:${param.trim()}` : 'none';
  }
  if (['exec', 'app', 'url', 'key', 'text'].includes(preset)) {
    return param.trim() ? `${preset}:${param.trim()}` : 'none';
  }
  if (preset === 'raw') return param.trim() || 'none';
  return 'none';
}

export function actionSummary(raw: string): string {
  const { preset, param } = parseAction(raw);
  const map: Record<string, string> = {
    none: '—',
    volume_up: 'Звук +',
    volume_down: 'Звук −',
    volume_mute: 'Mute',
    media_play_pause: 'Play/Pause',
    media_next: 'След.',
    media_prev: 'Пред.',
    media_stop: 'Стоп',
    brightness_up: 'Ярк. +',
    brightness_down: 'Ярк. −',
    click_left: 'ЛКМ',
    click_right: 'ПКМ',
    click_middle: 'СКМ',
    workspace_next: 'Стол →',
    workspace_prev: '← Стол',
    window_next: 'Окно →',
    window_prev: '← Окно',
    window_close: 'Закрыть',
    window_fullscreen: 'Полн. экр.',
    window_float: 'Плавающее',
    launcher: 'Лаунчер',
    dashboard: 'Дашборд',
    session: 'Сессия',
    mode_next: 'Режим →',
    mode_prev: '← Режим',
  };
  if (preset in map) return map[preset];
  if (preset.startsWith('scroll_')) {
    const arrow = { up: '↑', down: '↓', left: '←', right: '→' }[preset.slice(7)] || '';
    return `Скролл ${arrow}${param}`;
  }
  if (preset === 'key') return param.replaceAll('KEY_', '').slice(0, 12) || 'Клавиша';
  if (preset === 'workspace_num') return `Стол ${param}`;
  if (preset === 'mode_set') return 'Режим...';
  if (preset === 'exec') return (param.split(' ')[0] || 'Команда').slice(0, 12);
  if (preset === 'app') return param.replace(/\.desktop$/, '').split('.').pop()?.slice(0, 12) || 'Приложение';
  if (preset === 'url') return param.replace(/^https?:\/\/(www\.)?/, '').split('/')[0].slice(0, 12) || 'Сайт';
  if (preset === 'text') return 'Текст';
  return (param || '—').slice(0, 12);
}

function emptyButtons(): Record<string, string> {
  return Object.fromEntries(Object.keys(BUTTON_LABELS).map((k) => [k, 'none']));
}

function emptyGestures(): Record<string, string> {
  return Object.fromEntries(GESTURES.map((g) => [g.key, 'none']));
}

export function createDefaultConfig(): RingConfig {
  const km = { ...DEFAULT_KEYMAP };
  return {
    settings: {
      mode_button: 'KEY_NEXTSONG',
      hold_ms: 700,
      scroll_sensitivity: 0.04,
      scroll_invert: false,
      scroll_focused: false,
      touch_invert_x: true,
      touch_invert_y: true,
      notify: true,
      default_mode: 'scroll',
    },
    keymap: km,
    buttons: { ...BUTTON_LABELS },
    modes: [
      {
        id: 'scroll',
        name: 'Скролл',
        icon: 'input-mouse-symbolic',
        touch: 'scroll',
        buttons: {
          ...emptyButtons(),
          [km.up]: 'volume_up',
          [km.down]: 'volume_down',
          [km.left]: 'media_prev',
          [km.right]: 'media_next',
          [km.center]: 'media_play_pause',
          [km.camera]: 'volume_mute',
          KEY_MUTE: 'volume_mute',
        },
        gestures: {
          ...emptyGestures(),
          tap: 'media_play_pause',
          double_tap: 'volume_mute',
          swipe_up: 'scroll:up:3',
          swipe_down: 'scroll:down:3',
          swipe_left: 'scroll:left:3',
          swipe_right: 'scroll:right:3',
        },
      },
      {
        id: 'arrows',
        name: 'Стрелки',
        icon: 'input-keyboard-symbolic',
        touch: 'gestures',
        buttons: {
          ...emptyButtons(),
          [km.up]: 'key:KEY_UP',
          [km.down]: 'key:KEY_DOWN',
          [km.left]: 'key:KEY_LEFT',
          [km.right]: 'key:KEY_RIGHT',
          [km.center]: 'key:KEY_ENTER',
          [km.camera]: 'key:KEY_ESC',
        },
        gestures: {
          ...emptyGestures(),
          tap: 'key:KEY_ENTER',
          double_tap: 'key:KEY_BACKSPACE',
          hold: 'key:KEY_ESC',
          swipe_up: 'key:KEY_UP',
          swipe_down: 'key:KEY_DOWN',
          swipe_left: 'key:KEY_LEFT',
          swipe_right: 'key:KEY_RIGHT',
        },
      },
      {
        id: 'windows',
        name: 'Окна',
        icon: 'preferences-system-windows-symbolic',
        touch: 'gestures',
        buttons: {
          ...emptyButtons(),
          [km.up]: 'window:fullscreen',
          [km.down]: 'window:float',
          [km.left]: 'window:prev',
          [km.right]: 'window:next',
          [km.center]: 'drawer:toggle:launcher',
          [km.camera]: 'window:close',
        },
        gestures: {
          ...emptyGestures(),
          tap: 'drawer:toggle:launcher',
          double_tap: 'drawer:toggle:dashboard',
          hold: 'window:close',
          swipe_up: 'workspace:next',
          swipe_down: 'workspace:prev',
          swipe_left: 'window:prev',
          swipe_right: 'window:next',
        },
      },
      {
        id: 'apps',
        name: 'Команды',
        icon: 'system-run-symbolic',
        touch: 'gestures',
        buttons: {
          ...emptyButtons(),
          [km.up]: 'volume_up',
          [km.down]: 'volume_down',
          [km.left]: 'window:prev',
          [km.right]: 'window:next',
          [km.center]: 'drawer:toggle:launcher',
          [km.camera]: 'window:close',
        },
        gestures: {
          ...emptyGestures(),
          tap: 'drawer:toggle:launcher',
          double_tap: 'drawer:toggle:dashboard',
          swipe_up: 'workspace:next',
          swipe_down: 'workspace:prev',
          swipe_left: 'window:prev',
          swipe_right: 'window:next',
        },
      },
      {
        id: 'game',
        name: 'Игра',
        icon: 'applications-games-symbolic',
        touch: 'gestures',
        buttons: {
          ...emptyButtons(),
          [km.up]: 'key:KEY_1',
          [km.down]: 'key:KEY_2',
          [km.left]: 'key:KEY_3',
          [km.right]: 'key:KEY_4',
          [km.center]: 'key:KEY_SPACE',
          [km.camera]: 'key:KEY_ESC',
        },
        gestures: {
          ...emptyGestures(),
          tap: 'key:KEY_SPACE',
          double_tap: 'key:KEY_E',
          hold: 'key:KEY_TAB',
          swipe_up: 'key:KEY_W',
          swipe_down: 'key:KEY_S',
          swipe_left: 'key:KEY_A',
          swipe_right: 'key:KEY_D',
        },
      },
    ],
  };
}

function tomlStr(s: string): string {
  return JSON.stringify(s);
}

export function serializeToml(cfg: RingConfig): string {
  const lines: string[] = [
    '# Конфигурация миниатюрного пульта TL-X1 (ring-remote v1.0.0).',
    '# Общий формат для Linux, Windows и Android.',
    '',
    '[settings]',
  ];
  const s = cfg.settings;
  lines.push(`mode_button = ${tomlStr(s.mode_button)}`);
  lines.push(`hold_ms = ${Math.round(s.hold_ms)}`);
  lines.push(`scroll_sensitivity = ${Number(s.scroll_sensitivity)}`);
  lines.push(`scroll_invert = ${s.scroll_invert ? 'true' : 'false'}`);
  lines.push(`scroll_focused = ${s.scroll_focused ? 'true' : 'false'}`);
  lines.push(`touch_invert_x = ${s.touch_invert_x ? 'true' : 'false'}`);
  lines.push(`touch_invert_y = ${s.touch_invert_y ? 'true' : 'false'}`);
  lines.push(`notify = ${s.notify ? 'true' : 'false'}`);
  lines.push(`default_mode = ${tomlStr(s.default_mode)}`);

  lines.push('', '[keymap]');
  for (const [k, v] of Object.entries(cfg.keymap)) {
    lines.push(`${k} = ${tomlStr(v)}`);
  }

  lines.push('', '[buttons]');
  for (const [k, v] of Object.entries(cfg.buttons)) {
    lines.push(`${k} = ${tomlStr(v)}`);
  }

  for (const mode of cfg.modes) {
    lines.push('', '[[modes]]');
    lines.push(`id = ${tomlStr(mode.id)}`);
    lines.push(`name = ${tomlStr(mode.name)}`);
    lines.push(`icon = ${tomlStr(mode.icon)}`);
    lines.push(`touch = ${tomlStr(mode.touch)}`);
    lines.push('', '[modes.buttons]');
    for (const [k, v] of Object.entries(mode.buttons)) {
      lines.push(`${k} = ${tomlStr(v)}`);
    }
    lines.push('', '[modes.gestures]');
    for (const [k, v] of Object.entries(mode.gestures)) {
      lines.push(`${k} = ${tomlStr(v)}`);
    }
  }
  return lines.join('\n') + '\n';
}

export function parseToml(raw: string): RingConfig {
  const def = createDefaultConfig();
  const clean = raw.replace(/^\uFEFF/, '');
  let section = '';
  let currentMode: RingMode | null = null;
  const modes: RingMode[] = [];
  const settings: RingSettings = { ...def.settings };
  const keymap: Record<string, string> = { ...def.keymap };
  const buttons: Record<string, string> = { ...def.buttons };

  const unquote = (val: string) => {
    const t = val.trim();
    if (t.startsWith('"') && t.endsWith('"')) {
      try {
        return String(JSON.parse(t));
      } catch {
        return t.slice(1, -1);
      }
    }
    return t;
  };

  for (const lineRaw of clean.split(/\r?\n/)) {
    const line = lineRaw.trim();
    if (!line || line.startsWith('#')) continue;
    if (line === '[[modes]]') {
      currentMode = {
        id: `mode_${modes.length + 1}`,
        name: `Режим ${modes.length + 1}`,
        icon: 'input-mouse-symbolic',
        touch: 'gestures',
        buttons: emptyButtons(),
        gestures: emptyGestures(),
      };
      modes.push(currentMode);
      section = 'modes';
      continue;
    }
    if (line.startsWith('[') && line.endsWith(']')) {
      section = line.slice(1, -1).trim();
      continue;
    }
    const eq = line.indexOf('=');
    if (eq <= 0) continue;
    const k = unquote(line.slice(0, eq));
    const vRaw = line.slice(eq + 1).trim();
    const v = unquote(vRaw);

    if (section === 'settings') {
      if (k === 'mode_button') settings.mode_button = v.toUpperCase();
      if (k === 'hold_ms') settings.hold_ms = Math.max(250, Math.min(3000, parseInt(v, 10) || 700));
      if (k === 'scroll_sensitivity') settings.scroll_sensitivity = Math.max(0.001, Math.min(0.5, parseFloat(v) || 0.04));
      if (k === 'scroll_invert') settings.scroll_invert = v === 'true';
      if (k === 'scroll_focused') settings.scroll_focused = v === 'true';
      if (k === 'touch_invert_x') settings.touch_invert_x = v === 'true';
      if (k === 'touch_invert_y') settings.touch_invert_y = v === 'true';
      if (k === 'notify') settings.notify = v === 'true';
      if (k === 'default_mode') settings.default_mode = v;
    } else if (section === 'keymap') {
      keymap[k] = v.toUpperCase();
    } else if (section === 'buttons') {
      buttons[k.toUpperCase()] = v;
    } else if (section === 'modes' && currentMode) {
      if (k === 'id') currentMode.id = v;
      if (k === 'name') currentMode.name = v;
      if (k === 'icon') currentMode.icon = v;
      if (k === 'touch' && (v === 'scroll' || v === 'gestures' || v === 'off')) currentMode.touch = v;
    } else if (section === 'modes.buttons' && currentMode) {
      currentMode.buttons[k.toUpperCase()] = v;
    } else if (section === 'modes.gestures' && currentMode) {
      currentMode.gestures[k] = v;
    }
  }

  return {
    settings,
    keymap,
    buttons,
    modes: modes.length > 0 ? modes : def.modes,
  };
}
