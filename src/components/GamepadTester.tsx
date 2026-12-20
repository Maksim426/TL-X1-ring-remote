import React, {useEffect, useState} from 'react';
import {
  AlertTriangle,
  Gamepad2,
  Lock,
  Radio,
  Sparkles,
  WifiOff,
} from 'lucide-react';
import type {
  AppProfile,
  EventLogEntry,
  GamepadControlId,
  RawSignalId,
  RingDevice,
  RingSlotId,
  TabId,
} from '../types/app.ts';
import {
  GAMEPAD_CONTROL_MAP,
  PRO_PRICE_RUB,
  RAW_SIGNALS,
  RAW_SIGNAL_MAP,
  normalizeMac,
} from '../lib/defaults.ts';
import type {GamepadActiveMap} from '../lib/gamepadEngine.ts';

interface GamepadTesterProps {
  isPro: boolean;
  showHints: boolean;
  rings: Record<RingSlotId, RingDevice>;
  activeProfile: AppProfile;
  activeMap: GamepadActiveMap;
  eventLog: EventLogEntry[];
  onPressSignal: (slot: RingSlotId, rawSignal: RawSignalId, via?: string) => void;
  onReleaseSignal: (slot: RingSlotId, rawSignal: RawSignalId) => void;
  onReleaseAll: () => void;
  onSimultaneousProofTest: () => void;
  onToggleRing2: () => void;
  onSimulateMacMismatchRing2: () => void;
  onNavigateTab: (tab: TabId) => void;
  onClearLog: () => void;
}

const QUICK_SIM_SIGNALS: RawSignalId[] = [
  'btn_up',
  'btn_down',
  'btn_left',
  'btn_right',
  'btn_center',
  'btn_camera',
  'btn_power',
  'swipe_left',
  'swipe_right',
  'click',
  'hold',
];

export function GamepadTester({
  isPro,
  showHints,
  rings,
  activeProfile,
  activeMap,
  eventLog,
  onPressSignal,
  onReleaseSignal,
  onReleaseAll,
  onSimultaneousProofTest,
  onToggleRing2,
  onSimulateMacMismatchRing2,
  onNavigateTab,
  onClearLog,
}: GamepadTesterProps) {
  const [logFilter, setLogFilter] = useState<'all' | 'ring1' | 'ring2' | 'gamepad'>('all');
  const [hwGamepadName, setHwGamepadName] = useState<string | null>(null);
  const [hwPressedButtons, setHwPressedButtons] = useState<number[]>([]);

  // Poll browser Gamepad API when user has a real controller connected.
  useEffect(() => {
    let rafId = 0;
    const poll = () => {
      if (typeof navigator.getGamepads === 'function') {
        const pads = navigator.getGamepads();
        const pad = Array.from(pads).find(Boolean);
        if (pad) {
          setHwGamepadName(pad.id);
          const pressed: number[] = [];
          pad.buttons.forEach((b, idx) => {
            if (b.pressed) pressed.push(idx);
          });
          setHwPressedButtons((prev) =>
            prev.length === pressed.length && prev.every((v, i) => v === pressed[i])
              ? prev
              : pressed,
          );
        } else {
          setHwGamepadName((prev) => (prev === null ? null : null));
        }
      }
      rafId = requestAnimationFrame(poll);
    };
    rafId = requestAnimationFrame(poll);
    return () => cancelAnimationFrame(rafId);
  }, []);

  // Keyboard shortcuts to hold-test dual rings directly from PC keyboard.
  useEffect(() => {
    const keyMap: Record<string, {slot: RingSlotId; sig: RawSignalId}> = {
      KeyW: {slot: 'ring1', sig: 'btn_up'},
      KeyS: {slot: 'ring1', sig: 'btn_down'},
      KeyA: {slot: 'ring1', sig: 'btn_left'},
      KeyD: {slot: 'ring1', sig: 'btn_right'},
      KeyQ: {slot: 'ring1', sig: 'btn_center'},
      ArrowUp: {slot: 'ring2', sig: 'btn_up'},
      ArrowDown: {slot: 'ring2', sig: 'btn_down'},
      ArrowLeft: {slot: 'ring2', sig: 'btn_left'},
      ArrowRight: {slot: 'ring2', sig: 'btn_right'},
      KeyJ: {slot: 'ring2', sig: 'btn_left'},
      KeyK: {slot: 'ring2', sig: 'btn_down'},
      KeyL: {slot: 'ring2', sig: 'btn_right'},
      KeyI: {slot: 'ring2', sig: 'btn_up'},
      Space: {slot: 'ring2', sig: 'btn_center'},
    };

    const down = (e: KeyboardEvent) => {
      if (e.repeat) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      const mapped = keyMap[e.code];
      if (!mapped) return;
      e.preventDefault();
      onPressSignal(mapped.slot, mapped.sig, 'keyboard');
    };
    const up = (e: KeyboardEvent) => {
      const mapped = keyMap[e.code];
      if (!mapped) return;
      onReleaseSignal(mapped.slot, mapped.sig);
    };

    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    return () => {
      window.removeEventListener('keydown', down);
      window.removeEventListener('keyup', up);
    };
  }, [onPressSignal, onReleaseSignal]);

  const sourceBadge = (ctrl: GamepadControlId): string => {
    const info = activeMap[ctrl];
    if (!info?.active || info.sources.length === 0) return '';
    const has1 = info.sources.some((s) => s.slot === 'ring1');
    const has2 = info.sources.some((s) => s.slot === 'ring2');
    if (has1 && has2) return 'R1+R2';
    if (has1) return 'R1';
    return 'R2';
  };

  const renderControlCell = (ctrl: GamepadControlId, className = '') => {
    const info = activeMap[ctrl];
    const isActive = Boolean(info?.active);
    const src = sourceBadge(ctrl);
    const meta = GAMEPAD_CONTROL_MAP[ctrl];
    return (
      <div
        className={`flex flex-col items-center justify-center border font-semibold select-none transition-transform duration-75 ${className}`}
        style={{
          borderRadius: 'var(--wn-radius-sm)',
          backgroundColor: isActive ? 'var(--wn-accent)' : 'var(--wn-surface-alt)',
          color: isActive ? 'var(--wn-accent-ink)' : 'var(--wn-text)',
          borderColor: isActive ? 'var(--wn-accent)' : 'var(--wn-border-strong)',
          transform: isActive ? 'scale(0.95)' : 'scale(1)',
        }}
        aria-pressed={isActive}
      >
        <span className="text-sm leading-none wn-tabular">{meta.short}</span>
        {src ? <span className="text-[10px] opacity-85 mt-0.5 wn-tabular">{src}</span> : null}
      </div>
    );
  };

  const targetFor = (slot: RingSlotId, rawSignal: RawSignalId): string => {
    const mac = normalizeMac(rings[slot].mac);
    const binding = activeProfile.gamepadBindings.find(
      (b) => normalizeMac(b.mac) === mac && b.rawSignal === rawSignal,
    );
    return binding ? GAMEPAD_CONTROL_MAP[binding.control].short : '—';
  };

  const activeCount = Object.values(activeMap).filter((v) => v?.active).length;

  const filteredLog = eventLog.filter((item) => {
    if (logFilter === 'all') return true;
    return item.source === logFilter;
  });

  if (!isPro) {
    return (
      <section className="wn-panel max-w-2xl mx-auto space-y-4">
        <div className="flex items-start gap-3">
          <Lock className="w-5 h-5 mt-0.5 shrink-0" />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Виртуальный геймпад из 2 колец (Pro)
            </h2>
            <p className="text-sm wn-muted leading-relaxed">
              Объединяет потоки двух колец в один виртуальный контроллер с подсветкой нажатий,
              источником R1/R2, проверкой одинаковых жестов и фолбэком при потере кольца №2.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            className="wn-btn wn-btn-primary"
            onClick={() => onNavigateTab('pro')}
          >
            Открыть Pro за {PRO_PRICE_RUB} ₽
          </button>
          <button type="button" className="wn-btn" onClick={() => onNavigateTab('overview')}>
            К обзору
          </button>
        </div>
      </section>
    );
  }

  return (
    <div className="space-y-[var(--wn-gap)]">
      {/* Unified Visualizer */}
      <section className="wn-panel space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Gamepad2 className="w-5 h-5 shrink-0" />
            <div>
              <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                Виртуальный геймпад — тест в реальном времени
              </h2>
              {showHints ? (
                <p className="text-xs wn-muted">
                  Клавиатура: <span className="wn-tabular">WASD/Q</span> — кольцо №1,{' '}
                  <span className="wn-tabular">Стрелки / IJKL / Space</span> — кольцо №2.
                </p>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs wn-tabular wn-muted mr-1">
              Зажато: {activeCount}
            </span>
            <button
              type="button"
              className="wn-btn wn-btn-primary text-xs py-1.5 px-3"
              onClick={onSimultaneousProofTest}
            >
              <Sparkles className="w-3.5 h-3.5" />
              Одновременный тест «btn_up»
            </button>
            <button
              type="button"
              className="wn-btn text-xs py-1.5 px-3"
              onClick={onToggleRing2}
            >
              <WifiOff className="w-3.5 h-3.5" />
              {rings.ring2.connected ? 'Отключить кольцо №2' : 'Вернуть кольцо №2'}
            </button>
            <button
              type="button"
              className="wn-btn text-xs py-1.5 px-3"
              onClick={onSimulateMacMismatchRing2}
            >
              Тест смены MAC
            </button>
            <button type="button" className="wn-btn text-xs py-1.5 px-2.5" onClick={onReleaseAll}>
              Сброс
            </button>
          </div>
        </div>

        {!rings.ring2.connected ? (
          <div
            className="wn-sub p-3 flex items-center gap-2.5 text-xs"
            style={{borderColor: 'var(--wn-warn)'}}
          >
            <AlertTriangle className="w-4 h-4 shrink-0" style={{color: 'var(--wn-warn)'}} />
            <span>
              Кольцо №2 отключено.{' '}
              {activeProfile.singleRingFallback
                ? 'Фолбэк включён: удержание на кольце №1 также активирует кнопку A.'
                : 'Фолбэк выключен: работает только левое кольцо.'}
            </span>
          </div>
        ) : null}

        {/* Controller deck */}
        <div className="wn-sub p-5 space-y-4 max-w-3xl mx-auto w-full">
          {/* Shoulders / Triggers */}
          <div className="grid grid-cols-2 gap-4">
            <div className="grid grid-cols-2 gap-2">
              {renderControlCell('lt', 'h-10')}
              {renderControlCell('lb', 'h-10')}
            </div>
            <div className="grid grid-cols-2 gap-2">
              {renderControlCell('rb', 'h-10')}
              {renderControlCell('rt', 'h-10')}
            </div>
          </div>

          {/* Center body */}
          <div className="grid grid-cols-[1fr_auto_1fr] gap-4 items-center">
            {/* Left D-Pad */}
            <div className="grid grid-cols-3 gap-1.5 max-w-[160px] mx-auto w-full">
              <div />
              {renderControlCell('dpad_up', 'h-12 w-12')}
              <div />
              {renderControlCell('dpad_left', 'h-12 w-12')}
              <div
                className="h-12 w-12 rounded-sm border opacity-35"
                style={{borderColor: 'var(--wn-border)'}}
              />
              {renderControlCell('dpad_right', 'h-12 w-12')}
              <div />
              {renderControlCell('dpad_down', 'h-12 w-12')}
              <div />
            </div>

            {/* Select / Start */}
            <div className="flex flex-col sm:flex-row gap-2">
              {renderControlCell('select', 'h-9 px-3 min-w-[54px]')}
              {renderControlCell('start', 'h-9 px-3 min-w-[54px]')}
            </div>

            {/* Right Face Buttons */}
            <div className="grid grid-cols-3 gap-1.5 max-w-[160px] mx-auto w-full">
              <div />
              {renderControlCell('btn_y', 'h-12 w-12 rounded-full')}
              <div />
              {renderControlCell('btn_x', 'h-12 w-12 rounded-full')}
              <div />
              {renderControlCell('btn_b', 'h-12 w-12 rounded-full')}
              <div />
              {renderControlCell('btn_a', 'h-12 w-12 rounded-full')}
              <div />
            </div>
          </div>

          {/* Live browser Gamepad API readout */}
          <div className="pt-3 border-t wn-divider flex flex-wrap items-center justify-between gap-2 text-xs wn-muted">
            <span className="inline-flex items-center gap-1.5">
              <Radio className="w-3.5 h-3.5" />
              {hwGamepadName
                ? `Физический геймпад браузера: ${hwGamepadName}`
                : 'Gamepad API готов (подключите любой USB/BT-геймпад при необходимости)'}
            </span>
            {hwGamepadName ? (
              <span className="wn-tabular">
                Активные индексы: {hwPressedButtons.length ? hwPressedButtons.join(', ') : '—'}
              </span>
            ) : null}
          </div>
        </div>
      </section>

      {/* Dual ring holdable simulators */}
      <div className="grid md:grid-cols-2 gap-[var(--wn-gap)]">
        {(['ring1', 'ring2'] as RingSlotId[]).map((slot) => {
          const ring = rings[slot];
          return (
            <section key={slot} className="wn-panel space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold">{ring.label}</h3>
                  <div className="text-xs wn-muted wn-tabular">{ring.mac}</div>
                </div>
                <span
                  className="text-xs font-medium"
                  style={{color: ring.connected ? 'var(--wn-ok)' : 'var(--wn-err)'}}
                >
                  {ring.connected ? 'В сети' : 'Отключено'}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {QUICK_SIM_SIGNALS.filter((id) =>
                  RAW_SIGNALS.some((s) => s.id === id),
                ).map((sigId) => {
                  const meta = RAW_SIGNAL_MAP[sigId];
                  const target = targetFor(slot, sigId);
                  return (
                    <button
                      key={sigId}
                      type="button"
                      disabled={!ring.connected}
                      className="wn-btn justify-between text-xs py-2 px-2.5 touch-none select-none"
                      onPointerDown={() => onPressSignal(slot, sigId, 'simulator')}
                      onPointerUp={() => onReleaseSignal(slot, sigId)}
                      onPointerLeave={() => onReleaseSignal(slot, sigId)}
                      onPointerCancel={() => onReleaseSignal(slot, sigId)}
                      onKeyDown={(e) => {
                        if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) {
                          e.preventDefault();
                          onPressSignal(slot, sigId, 'simulator');
                        }
                      }}
                      onKeyUp={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          onReleaseSignal(slot, sigId);
                        }
                      }}
                    >
                      <span className="truncate">{meta.shortLabel}</span>
                      <span className="wn-tabular opacity-75">{target}</span>
                    </button>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>

      {/* Live Routing Log */}
      <section className="wn-panel space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Журнал маршрутизации (MAC + сигнал → геймпад)</h3>
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ['all', 'Все'],
                ['gamepad', 'Геймпад'],
                ['ring1', 'Кольцо №1'],
                ['ring2', 'Кольцо №2'],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={`wn-btn text-xs py-1 px-2.5 ${logFilter === id ? 'wn-btn-primary' : 'wn-btn-ghost'}`}
                onClick={() => setLogFilter(id)}
              >
                {label}
              </button>
            ))}
            {eventLog.length > 0 ? (
              <button
                type="button"
                className="wn-btn-ghost text-xs px-2 py-1 rounded cursor-pointer"
                onClick={onClearLog}
              >
                Очистить
              </button>
            ) : null}
          </div>
        </div>

        {filteredLog.length === 0 ? (
          <div className="wn-sub p-3 text-xs wn-muted">
            Нажмите «Одновременный тест «btn_up»» или зажмите любую кнопку кольца выше.
          </div>
        ) : (
          <div className="divide-y wn-divider max-h-52 overflow-y-auto">
            {filteredLog.slice(0, 20).map((entry) => (
              <div key={entry.id} className="py-2 flex items-baseline justify-between gap-3 text-xs">
                <div className="min-w-0 flex items-baseline gap-2.5">
                  <span className="wn-tabular wn-muted shrink-0">
                    {new Date(entry.ts).toLocaleTimeString('ru-RU', {
                      hour: '2-digit',
                      minute: '2-digit',
                      second: '2-digit',
                    })}
                  </span>
                  <span className="font-medium truncate">{entry.message}</span>
                  {entry.detail ? (
                    <span className="wn-muted wn-tabular hidden sm:inline truncate">
                      {entry.detail}
                    </span>
                  ) : null}
                </div>
                <span className="wn-muted wn-tabular text-[11px] uppercase shrink-0">
                  {entry.source}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
