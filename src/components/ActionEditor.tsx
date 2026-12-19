import { useEffect, useState } from 'react';
import { Keyboard } from 'lucide-react';
import { ACTION_PRESETS, buildAction, parseAction, type RingMode } from '../tlx1/config';

interface ActionEditorProps {
  value: string;
  modes: RingMode[];
  onChange: (raw: string) => void;
}

const KEY_TO_EV: Record<string, string> = {
  ' ': 'KEY_SPACE',
  Enter: 'KEY_ENTER',
  Escape: 'KEY_ESC',
  Backspace: 'KEY_BACKSPACE',
  Tab: 'KEY_TAB',
  Delete: 'KEY_DELETE',
  Insert: 'KEY_INSERT',
  Home: 'KEY_HOME',
  End: 'KEY_END',
  PageUp: 'KEY_PAGEUP',
  PageDown: 'KEY_PAGEDOWN',
  ArrowUp: 'KEY_UP',
  ArrowDown: 'KEY_DOWN',
  ArrowLeft: 'KEY_LEFT',
  ArrowRight: 'KEY_RIGHT',
  '-': 'KEY_MINUS',
  '=': 'KEY_EQUAL',
  ',': 'KEY_COMMA',
  '.': 'KEY_DOT',
  '/': 'KEY_SLASH',
};

function evKeyFromEvent(e: KeyboardEvent): string | null {
  if (e.key in KEY_TO_EV) return KEY_TO_EV[e.key];
  if (/^F([1-9]|1[0-2])$/.test(e.key)) return `KEY_${e.key}`;
  if (e.key.length === 1 && /^[a-z0-9]$/i.test(e.key)) return `KEY_${e.key.toUpperCase()}`;
  return null;
}

export function ActionEditor({ value, modes, onChange }: ActionEditorProps) {
  const { preset, param } = parseAction(value);
  const presetMeta = ACTION_PRESETS.find((p) => p.id === preset) ?? ACTION_PRESETS[ACTION_PRESETS.length - 1];
  const [capturing, setCapturing] = useState(false);

  useEffect(() => {
    if (!capturing) return;
    const onKeyDown = (e: KeyboardEvent) => {
      e.preventDefault();
      e.stopPropagation();
      if (['Control', 'Shift', 'Alt', 'Meta'].includes(e.key)) return;
      if (e.key === 'Escape' && !e.ctrlKey && !e.altKey && !e.shiftKey && !e.metaKey) {
        setCapturing(false);
        return;
      }
      const key = evKeyFromEvent(e);
      if (!key) return;
      const mods: string[] = [];
      if (e.ctrlKey) mods.push('KEY_LEFTCTRL');
      if (e.altKey) mods.push('KEY_LEFTALT');
      if (e.shiftKey) mods.push('KEY_LEFTSHIFT');
      if (e.metaKey) mods.push('KEY_LEFTMETA');
      onChange(buildAction('key', [...mods, key].join('+')));
      setCapturing(false);
    };
    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [capturing, onChange]);

  const handlePresetChange = (nextPreset: string) => {
    const meta = ACTION_PRESETS.find((p) => p.id === nextPreset);
    if (!meta) return;
    let defaultParam = '';
    if (meta.kind === 'scroll_amount') defaultParam = '3';
    else if (meta.kind === 'workspace_num') defaultParam = '1';
    else if (meta.kind === 'mode_id') defaultParam = modes[0]?.id ?? '';
    onChange(buildAction(nextPreset, defaultParam));
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <select
        value={preset}
        onChange={(e) => handlePresetChange(e.target.value)}
        className="h-9 rounded-md border border-[#2a2e35] bg-[#15171a] px-2.5 text-sm text-[#f2f4f7] focus:border-[#f2f4f7] focus:outline-none"
      >
        {ACTION_PRESETS.map((p) => (
          <option key={p.id} value={p.id}>
            {p.label}
          </option>
        ))}
      </select>

      {presetMeta.kind === 'command' && (
        <input
          type="text"
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          placeholder="Команда для терминала (например: kitty -e htop)"
          className="h-9 min-w-[210px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 font-mono text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'app' && (
        <input
          type="text"
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          placeholder="firefox.desktop или путь к приложению"
          className="h-9 min-w-[210px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 font-mono text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'url' && (
        <input
          type="text"
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          placeholder="https://example.com"
          className="h-9 min-w-[210px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 font-mono text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'text' && (
        <input
          type="text"
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          placeholder="Текст для ввода"
          className="h-9 min-w-[210px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'raw' && (
        <input
          type="text"
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          placeholder="exec:... или drawer:toggle:launcher"
          className="h-9 min-w-[210px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 font-mono text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'key' && (
        <>
          <input
            type="text"
            value={param}
            onChange={(e) => onChange(buildAction(preset, e.target.value))}
            placeholder="KEY_LEFTCTRL+KEY_C"
            className="h-9 min-w-[170px] flex-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 font-mono text-xs text-[#f2f4f7] placeholder-[#6b7280] focus:border-[#f2f4f7] focus:outline-none"
          />
          <button
            type="button"
            onClick={() => setCapturing((v) => !v)}
            className={`inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border px-3 text-xs font-medium transition-colors ${
              capturing
                ? 'border-[#f2f4f7] bg-[#f2f4f7] text-[#0e0f11]'
                : 'border-[#2a2e35] bg-[#1c1f24] text-[#f2f4f7] hover:border-[#4b5260]'
            }`}
          >
            <Keyboard className="h-3.5 w-3.5" />
            {capturing ? 'Нажмите клавишу…' : 'Записать'}
          </button>
        </>
      )}

      {(presetMeta.kind === 'scroll_amount' || presetMeta.kind === 'workspace_num') && (
        <input
          type="number"
          min={1}
          max={presetMeta.kind === 'scroll_amount' ? 50 : 99}
          value={param || (presetMeta.kind === 'scroll_amount' ? '3' : '1')}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          className="h-9 w-20 rounded-md border border-[#2a2e35] bg-[#15171a] px-2.5 font-mono text-xs tabular-nums text-[#f2f4f7] focus:border-[#f2f4f7] focus:outline-none"
        />
      )}

      {presetMeta.kind === 'mode_id' && (
        <select
          value={param}
          onChange={(e) => onChange(buildAction(preset, e.target.value))}
          className="h-9 rounded-md border border-[#2a2e35] bg-[#15171a] px-2.5 text-sm text-[#f2f4f7] focus:border-[#f2f4f7] focus:outline-none"
        >
          {modes.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      )}
    </div>
  );
}
