import { useRef, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { actionSummary, PHYSICAL_SLOTS, type RingConfig } from '../tlx1/config';

interface SimLogItem {
  id: number;
  time: string;
  source: string;
  action: string;
  modeName: string;
}

interface SimulatorViewProps {
  config: RingConfig;
  activeModeId: string;
  onActivateMode: (modeId: string) => void;
}

export function SimulatorView({ config, activeModeId, onActivateMode }: SimulatorViewProps) {
  const [logs, setLogs] = useState<SimLogItem[]>([]);
  const [feedback, setFeedback] = useState<string>('Нажмите кнопку на кольце или проведите свайп по сенсору');
  const [pressedSlot, setPressedSlot] = useState<string | null>(null);
  const [touchOrigin, setTouchOrigin] = useState<{ x: number; y: number; t: number } | null>(null);
  const [touchPos, setTouchPos] = useState<{ x: number; y: number } | null>(null);

  const holdTimerRef = useRef<number | null>(null);
  const holdFiredRef = useRef(false);
  const tapTimerRef = useRef<number | null>(null);
  const pendingTapRef = useRef(false);
  const touchHoldTimerRef = useRef<number | null>(null);
  const touchHoldFiredRef = useRef(false);
  const logSeqRef = useRef(1);

  const modeIndex = Math.max(0, config.modes.findIndex((m) => m.id === activeModeId));
  const mode = config.modes[modeIndex] ?? config.modes[0];

  const pushLog = (source: string, action: string, modeName = mode.name) => {
    const t = new Date().toLocaleTimeString('ru-RU', { hour12: false });
    setFeedback(`${source} → ${action || 'none'}`);
    setLogs((prev) => [{ id: logSeqRef.current++, time: t, source, action: action || 'none', modeName }, ...prev].slice(0, 14));
  };

  const handleBtnDown = (slot: string) => {
    setPressedSlot(slot);
    holdFiredRef.current = false;
    const evKey = config.keymap[slot];
    if (evKey === config.settings.mode_button) {
      holdTimerRef.current = window.setTimeout(() => {
        holdFiredRef.current = true;
        const nextMode = config.modes[(modeIndex + 1) % config.modes.length];
        onActivateMode(nextMode.id);
        pushLog(`Удержание ${evKey}`, `mode:next → ${nextMode.name}`, nextMode.name);
      }, config.settings.hold_ms);
    }
  };

  const handleBtnUp = (slot: string) => {
    setPressedSlot(null);
    if (holdTimerRef.current) {
      window.clearTimeout(holdTimerRef.current);
      holdTimerRef.current = null;
    }
    const evKey = config.keymap[slot];
    if (evKey === config.settings.mode_button && holdFiredRef.current) {
      return;
    }
    const raw = mode.buttons[evKey] ?? 'none';
    pushLog(`Кнопка ${evKey}`, raw);
    if (raw === 'mode:next') {
      onActivateMode(config.modes[(modeIndex + 1) % config.modes.length].id);
    } else if (raw === 'mode:prev') {
      onActivateMode(config.modes[(modeIndex - 1 + config.modes.length) % config.modes.length].id);
    } else if (raw.startsWith('mode:set:')) {
      const tid = raw.slice(9);
      if (config.modes.some((m) => m.id === tid)) onActivateMode(tid);
    }
  };

  const handleSurfaceDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setTouchOrigin({ x, y, t: performance.now() });
    setTouchPos({ x, y });
    touchHoldFiredRef.current = false;

    if (mode.touch !== 'off') {
      touchHoldTimerRef.current = window.setTimeout(() => {
        touchHoldFiredRef.current = true;
        pushLog('Жест hold', mode.gestures.hold ?? 'none');
      }, config.settings.hold_ms);
    }
  };

  const handleSurfaceMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!touchOrigin) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setTouchPos({ x, y });
    const dist = Math.hypot(x - touchOrigin.x, y - touchOrigin.y);
    if (dist > 18 && touchHoldTimerRef.current) {
      window.clearTimeout(touchHoldTimerRef.current);
      touchHoldTimerRef.current = null;
    }
  };

  const handleSurfaceUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!touchOrigin) return;
    if (touchHoldTimerRef.current) {
      window.clearTimeout(touchHoldTimerRef.current);
      touchHoldTimerRef.current = null;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const dx = x - touchOrigin.x;
    const dy = y - touchOrigin.y;
    const dur = performance.now() - touchOrigin.t;
    setTouchOrigin(null);
    setTouchPos(null);

    if (touchHoldFiredRef.current || mode.touch === 'off') return;

    const moved = Math.max(Math.abs(dx), Math.abs(dy));
    if (moved >= 36) {
      if (mode.touch === 'scroll') {
        const inv = config.settings.scroll_invert ? -1 : 1;
        if (Math.abs(dy) >= Math.abs(dx)) {
          pushLog('Тачпад скролл', dy * inv < 0 ? 'REL_WHEEL +3 (вверх)' : 'REL_WHEEL -3 (вниз)');
        } else {
          pushLog('Тачпад скролл', dx * inv < 0 ? 'REL_HWHEEL -3 (влево)' : 'REL_HWHEEL +3 (вправо)');
        }
      } else {
        const invX = config.settings.touch_invert_x ? -1 : 1;
        const invY = config.settings.touch_invert_y ? -1 : 1;
        const sdx = dx * invX;
        const sdy = dy * invY;
        let g = 'swipe_right';
        if (Math.abs(sdx) >= Math.abs(sdy)) g = sdx > 0 ? 'swipe_right' : 'swipe_left';
        else g = sdy > 0 ? 'swipe_down' : 'swipe_up';
        pushLog(`Жест ${g}`, mode.gestures[g] ?? 'none');
      }
      return;
    }

    if (dur < 400) {
      if (pendingTapRef.current) {
        pendingTapRef.current = false;
        if (tapTimerRef.current) window.clearTimeout(tapTimerRef.current);
        pushLog('Жест double_tap', mode.gestures.double_tap ?? 'none');
      } else {
        pendingTapRef.current = true;
        tapTimerRef.current = window.setTimeout(() => {
          pendingTapRef.current = false;
          pushLog('Жест tap', mode.gestures.tap ?? 'none');
        }, 280);
      }
    }
  };

  return (
    <div className="mx-auto max-w-[1200px] px-6 py-8">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-[#2a2e35] pb-6">
        <div>
          <h1 className="font-[var(--font-display)] text-2xl font-semibold tracking-tight text-[#f2f4f7]">
            Симулятор пульта TL-X1
          </h1>
          <p className="mt-1.5 text-sm text-[#9aa2ae]">
            Активный режим: <span className="text-[#f2f4f7]">{mode.name}</span>
            <span className="mx-2" aria-hidden="true">·</span>
            Поверхность: {mode.touch === 'scroll' ? 'скролл' : mode.touch === 'gestures' ? 'жесты' : 'выключена'}
            <span className="mx-2" aria-hidden="true">·</span>
            Смена режима: удержание {config.settings.mode_button} ({config.settings.hold_ms} мс)
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5 rounded-lg border border-[#2a2e35] bg-[#15171a] p-1">
          {config.modes.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => onActivateMode(m.id)}
              className={`whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                m.id === mode.id
                  ? 'bg-[#f2f4f7] text-[#0e0f11]'
                  : 'text-[#9aa2ae] hover:text-[#f2f4f7]'
              }`}
            >
              {m.name}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr]">
        {/* Interactive Hardware Controls */}
        <div className="grid gap-6 md:grid-cols-2">
          {/* Physical 7-button pad */}
          <div className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
            <h2 className="mb-1 text-sm font-semibold text-[#f2f4f7]">Физические кнопки</h2>
            <p className="mb-6 text-xs text-[#9aa2ae]">Нажмите или удерживайте кнопку смены режима</p>
            <div className="mx-auto grid w-fit grid-cols-3 gap-3">
              {[0, 1, 2, 3].map((r) =>
                [0, 1, 2].map((c) => {
                  const slot = PHYSICAL_SLOTS.find((s) => s.row === r && s.col === c);
                  if (!slot) return <div key={`${r}-${c}`} />;
                  const evKey = config.keymap[slot.slot];
                  const isModeBtn = evKey === config.settings.mode_button;
                  const isDown = pressedSlot === slot.slot;
                  const isBottom = slot.slot === 'power' || slot.slot === 'camera';
                  return (
                    <button
                      key={slot.slot}
                      type="button"
                      onPointerDown={() => handleBtnDown(slot.slot)}
                      onPointerUp={() => handleBtnUp(slot.slot)}
                      onPointerLeave={() => pressedSlot === slot.slot && handleBtnUp(slot.slot)}
                      className={`flex flex-col items-center justify-center border transition-all duration-150 select-none ${
                        isBottom ? 'h-14 w-[78px] rounded-2xl' : 'h-[76px] w-[76px] rounded-full'
                      } ${
                        isDown
                          ? 'scale-95 border-[#f2f4f7] bg-[#f2f4f7] text-[#0e0f11]'
                          : isModeBtn
                          ? 'border-[#6b7280] bg-[#1c1f24] text-[#f2f4f7] hover:border-[#f2f4f7]'
                          : 'border-[#2a2e35] bg-[#1c1f24] text-[#f2f4f7] hover:border-[#6b7280]'
                      }`}
                    >
                      <span className="text-sm font-bold leading-none">{slot.glyph}</span>
                      <span className={`mt-1.5 max-w-[66px] truncate text-[10px] ${isDown ? 'text-[#0e0f11]/75' : 'text-[#9aa2ae]'}`}>
                        {actionSummary(mode.buttons[evKey] ?? 'none')}
                      </span>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Interactive touch ring surface */}
          <div className="flex flex-col rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
            <h2 className="mb-1 text-sm font-semibold text-[#f2f4f7]">Сенсорное кольцо</h2>
            <p className="mb-5 text-xs text-[#9aa2ae]">
              Тап, двойной тап, удержание или свайп мышью
            </p>
            <div
              onPointerDown={handleSurfaceDown}
              onPointerMove={handleSurfaceMove}
              onPointerUp={handleSurfaceUp}
              className="relative flex min-h-[250px] flex-1 cursor-crosshair select-none items-center justify-center overflow-hidden rounded-full border border-[#3a404a] bg-[#0e0f11]"
            >
              <div className="pointer-events-none h-24 w-24 rounded-full border border-[#2a2e35]" />
              <div className="pointer-events-none absolute top-4 text-xs text-[#6b7280]">▲ вверх</div>
              <div className="pointer-events-none absolute bottom-4 text-xs text-[#6b7280]">▼ вниз</div>
              <div className="pointer-events-none absolute left-4 text-xs text-[#6b7280]">◄</div>
              <div className="pointer-events-none absolute right-4 text-xs text-[#6b7280]">►</div>
              {touchOrigin && touchPos && (
                <svg className="pointer-events-none absolute inset-0 h-full w-full">
                  <line
                    x1={touchOrigin.x}
                    y1={touchOrigin.y}
                    x2={touchPos.x}
                    y2={touchPos.y}
                    stroke="#f2f4f7"
                    strokeWidth="2"
                  />
                  <circle cx={touchPos.x} cy={touchPos.y} r="6" fill="#f2f4f7" />
                </svg>
              )}
            </div>
            <p className="mt-4 text-center text-xs text-[#9aa2ae]">
              Инверсия: X={config.settings.touch_invert_x ? 'вкл' : 'выкл'} · Y={config.settings.touch_invert_y ? 'вкл' : 'выкл'}
            </p>
          </div>
        </div>

        {/* Live event log */}
        <div className="flex flex-col rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-[#f2f4f7]">Журнал распознанных событий</h2>
            <button
              type="button"
              onClick={() => {
                setLogs([]);
                setFeedback('Журнал очищен');
              }}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#2a2e35] bg-[#1c1f24] px-2.5 py-1 text-xs text-[#9aa2ae] hover:text-[#f2f4f7]"
            >
              <RotateCcw className="h-3 w-3" />
              Очистить
            </button>
          </div>

          <div className="mb-4 rounded-lg border border-[#2a2e35] bg-[#0e0f11] px-4 py-3 font-mono text-xs text-[#f2f4f7]">
            {feedback}
          </div>

          <div className="flex-1 divide-y divide-[#22262c] overflow-y-auto font-mono text-xs">
            {logs.length === 0 ? (
              <p className="py-10 text-center font-sans text-sm text-[#6b7280]">
                События появятся здесь после нажатий или свайпов
              </p>
            ) : (
              logs.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-4 py-2.5">
                  <div className="min-w-0">
                    <span className="tabular-nums text-[#6b7280]">{item.time}</span>
                    <span className="mx-2 text-[#3a404a]">·</span>
                    <span className="text-[#f2f4f7]">{item.source}</span>
                  </div>
                  <div className="shrink-0 text-right text-[#9aa2ae]">{item.action}</div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
