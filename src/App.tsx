import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, Copy, Download, Plus, RotateCcw, Trash2, Upload } from 'lucide-react';
import {
  actionSummary,
  createDefaultConfig,
  GESTURES,
  parseToml,
  PHYSICAL_SLOTS,
  serializeToml,
  TOUCH_MODES,
  type RingConfig,
  type RingMode,
  type TouchMode,
} from './tlx1/config';
import { ActionEditor } from './components/ActionEditor';
import { SimulatorView } from './components/SimulatorView';
import { PlatformsView } from './components/PlatformsView';
import { GithubCiView } from './components/GithubCiView';

type AppTab = 'configurator' | 'simulator' | 'platforms' | 'github';

const STORAGE_KEY = 'tlx1_ring_remote_config_v1';

function loadInitialConfig(): RingConfig {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return parseToml(raw);
  } catch {
    // Fallback to default config
  }
  return createDefaultConfig();
}

export default function App() {
  const [tab, setTab] = useState<AppTab>('configurator');
  const [config, setConfig] = useState<RingConfig>(loadInitialConfig);
  const [selectedModeIdx, setSelectedModeIdx] = useState(0);
  const [activeModeId, setActiveModeId] = useState<string>(() => config.settings.default_mode || config.modes[0]?.id || 'scroll');
  const [selectedSlot, setSelectedSlot] = useState<string>('up');
  const [copiedToml, setCopiedToml] = useState(false);
  const [notice, setNotice] = useState('');
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const tomlText = useMemo(() => serializeToml(config), [config]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, tomlText);
    } catch {
      // Ignore storage quota issues
    }
  }, [tomlText]);

  const safeIdx = Math.max(0, Math.min(selectedModeIdx, config.modes.length - 1));
  const currentMode: RingMode = config.modes[safeIdx];

  const showNotice = (msg: string) => {
    setNotice(msg);
    window.setTimeout(() => setNotice((prev) => (prev === msg ? '' : prev)), 2200);
  };

  const updateCurrentMode = (updater: (mode: RingMode) => RingMode) => {
    setConfig((prev) => {
      const nextModes = [...prev.modes];
      nextModes[safeIdx] = updater(nextModes[safeIdx]);
      return { ...prev, modes: nextModes };
    });
  };

  const updateSetting = <K extends keyof RingConfig['settings']>(key: K, value: RingConfig['settings'][K]) => {
    setConfig((prev) => ({
      ...prev,
      settings: { ...prev.settings, [key]: value },
    }));
  };

  const addMode = () => {
    const id = `custom_${Date.now().toString(36)}`;
    const newMode: RingMode = {
      id,
      name: `Режим ${config.modes.length + 1}`,
      icon: 'starred-symbolic',
      touch: 'gestures',
      buttons: Object.fromEntries(Object.keys(config.buttons).map((k) => [k, 'none'])),
      gestures: Object.fromEntries(GESTURES.map((g) => [g.key, 'none'])),
    };
    setConfig((prev) => ({ ...prev, modes: [...prev.modes, newMode] }));
    setSelectedModeIdx(config.modes.length);
  };

  const duplicateMode = () => {
    const base = currentMode;
    const copy: RingMode = {
      ...base,
      id: `${base.id}_copy_${Date.now().toString(36).slice(-3)}`,
      name: `${base.name} (копия)`,
      buttons: { ...base.buttons },
      gestures: { ...base.gestures },
    };
    setConfig((prev) => {
      const nextModes = [...prev.modes];
      nextModes.splice(safeIdx + 1, 0, copy);
      return { ...prev, modes: nextModes };
    });
    setSelectedModeIdx(safeIdx + 1);
  };

  const deleteMode = () => {
    if (config.modes.length <= 1) return;
    setConfig((prev) => {
      const removed = prev.modes[safeIdx];
      const nextModes = prev.modes.filter((_, i) => i !== safeIdx);
      const nextDefault = prev.settings.default_mode === removed.id ? nextModes[0].id : prev.settings.default_mode;
      if (activeModeId === removed.id) setActiveModeId(nextModes[0].id);
      return { ...prev, settings: { ...prev.settings, default_mode: nextDefault }, modes: nextModes };
    });
    setSelectedModeIdx(Math.max(0, safeIdx - 1));
  };

  const downloadToml = () => {
    const blob = new Blob([tomlText], { type: 'application/toml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'config.toml';
    a.click();
    URL.revokeObjectURL(url);
    showNotice('config.toml скачан');
  };

  const copyToml = () => {
    navigator.clipboard?.writeText(tomlText).catch(() => {});
    setCopiedToml(true);
    window.setTimeout(() => setCopiedToml(false), 1500);
    showNotice('TOML скопирован в буфер');
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    const parsed = parseToml(text);
    setConfig(parsed);
    setSelectedModeIdx(0);
    setActiveModeId(parsed.settings.default_mode || parsed.modes[0].id);
    e.target.value = '';
    showNotice(`Импортирован ${file.name}`);
  };

  const resetAll = () => {
    const def = createDefaultConfig();
    setConfig(def);
    setSelectedModeIdx(0);
    setActiveModeId(def.settings.default_mode);
    showNotice('Сброшено к стандартным режимам');
  };

  const selectedSlotMeta = PHYSICAL_SLOTS.find((s) => s.slot === selectedSlot) ?? PHYSICAL_SLOTS[0];
  const selectedEvKey = config.keymap[selectedSlotMeta.slot];

  return (
    <div className="min-h-screen bg-[#0e0f11] text-[#f2f4f7]">
      <input
        ref={fileInputRef}
        type="file"
        accept=".toml,.txt"
        onChange={handleImportFile}
        className="hidden"
      />

      {/* Top Bar Contract: Brand — 4 nav links — 1 primary action */}
      <header className="sticky top-0 z-30 border-b border-[#2a2e35] bg-[#0e0f11]/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-8 px-6">
          <button
            type="button"
            onClick={() => setTab('configurator')}
            className="shrink-0 whitespace-nowrap font-[var(--font-display)] text-lg font-semibold tracking-tight text-[#f2f4f7]"
          >
            TL-X1 Remote
          </button>

          <nav className="hidden items-center gap-6 md:flex">
            {(
              [
                ['configurator', 'Конфигуратор'],
                ['simulator', 'Симулятор'],
                ['platforms', 'Платформы'],
                ['github', 'GitHub CI'],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`shrink-0 whitespace-nowrap border-b-2 py-1 text-sm font-medium transition-colors ${
                  tab === id
                    ? 'border-[#f2f4f7] text-[#f2f4f7]'
                    : 'border-transparent text-[#9aa2ae] hover:text-[#f2f4f7]'
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          <button
            type="button"
            onClick={downloadToml}
            className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md bg-[#f2f4f7] px-4 py-2 text-xs font-semibold text-[#0e0f11] transition-colors hover:bg-[#dce1e8]"
          >
            <Download className="h-3.5 w-3.5" />
            Скачать config.toml
          </button>
        </div>

        {/* Mobile navigation row */}
        <div className="flex gap-2 overflow-x-auto border-t border-[#22262c] px-4 py-2 md:hidden">
          {(
            [
              ['configurator', 'Конфигуратор'],
              ['simulator', 'Симулятор'],
              ['platforms', 'Платформы'],
              ['github', 'GitHub CI'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`shrink-0 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium ${
                tab === id ? 'bg-[#f2f4f7] text-[#0e0f11]' : 'bg-[#15171a] text-[#9aa2ae]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {tab === 'configurator' && (
        <main className="mx-auto grid max-w-[1440px] gap-0 lg:grid-cols-[248px_1fr]">
          {/* Sidebar: modes */}
          <aside className="border-b border-[#2a2e35] bg-[#111316] p-4 lg:min-h-[calc(100vh-64px)] lg:border-b-0 lg:border-r">
            <div className="mb-3 px-2 text-xs font-medium text-[#9aa2ae]">Режимы пульта</div>
            <div className="space-y-1">
              {config.modes.map((m, idx) => {
                const isSel = idx === safeIdx;
                const isAct = m.id === activeModeId;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setSelectedModeIdx(idx)}
                    className={`flex w-full items-center justify-between rounded-md px-3 py-2.5 text-left text-sm transition-colors ${
                      isSel
                        ? 'bg-[#1c1f24] font-medium text-[#f2f4f7]'
                        : 'text-[#9aa2ae] hover:bg-[#171a1e] hover:text-[#f2f4f7]'
                    }`}
                  >
                    <span className="truncate">{m.name}</span>
                    {isAct && <span className="ml-2 text-xs text-[#f2f4f7]">●</span>}
                  </button>
                );
              })}
            </div>

            <div className="mt-4 space-y-2 border-t border-[#22262c] pt-4">
              <button
                type="button"
                onClick={addMode}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 py-2 text-xs font-medium text-[#f2f4f7] hover:border-[#6b7280]"
              >
                <Plus className="h-3.5 w-3.5" />
                Добавить режим
              </button>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={duplicateMode}
                  className="rounded-md border border-[#2a2e35] bg-[#15171a] px-2 py-1.5 text-xs text-[#9aa2ae] hover:text-[#f2f4f7]"
                >
                  Копия
                </button>
                <button
                  type="button"
                  onClick={deleteMode}
                  disabled={config.modes.length <= 1}
                  className="inline-flex items-center justify-center gap-1 rounded-md border border-[#2a2e35] bg-[#15171a] px-2 py-1.5 text-xs text-[#9aa2ae] hover:text-[#f2f4f7] disabled:opacity-40"
                >
                  <Trash2 className="h-3 w-3" />
                  Удалить
                </button>
              </div>
            </div>

            <div className="mt-6 space-y-2 border-t border-[#22262c] pt-4">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 py-2 text-xs text-[#cbd2dc] hover:border-[#6b7280]"
              >
                <Upload className="h-3.5 w-3.5" />
                Импорт .toml
              </button>
              <button
                type="button"
                onClick={resetAll}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 py-2 text-xs text-[#9aa2ae] hover:text-[#f2f4f7]"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Сброс к стандарту
              </button>
            </div>
            {notice && <p className="mt-4 px-1 text-xs text-[#f2f4f7]">{notice}</p>}
          </aside>

          {/* Main Editor */}
          <div className="space-y-8 p-6 lg:p-8">
            <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#2a2e35] pb-6">
              <div className="min-w-[240px] flex-1">
                <label className="text-xs text-[#9aa2ae]">Название режима</label>
                <input
                  type="text"
                  value={currentMode.name}
                  onChange={(e) => updateCurrentMode((m) => ({ ...m, name: e.target.value }))}
                  className="mt-1 block w-full max-w-sm rounded-md border border-[#2a2e35] bg-[#15171a] px-3 py-2 font-[var(--font-display)] text-lg font-semibold text-[#f2f4f7] focus:border-[#f2f4f7] focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-end gap-3">
                <div>
                  <label className="block text-xs text-[#9aa2ae]">Поведение сенсора</label>
                  <select
                    value={currentMode.touch}
                    onChange={(e) => updateCurrentMode((m) => ({ ...m, touch: e.target.value as TouchMode }))}
                    className="mt-1 h-10 rounded-md border border-[#2a2e35] bg-[#15171a] px-3 text-sm text-[#f2f4f7] focus:border-[#f2f4f7] focus:outline-none"
                  >
                    {TOUCH_MODES.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setActiveModeId(currentMode.id);
                    showNotice(`Активен режим «${currentMode.name}»`);
                  }}
                  className={`h-10 whitespace-nowrap rounded-md border px-4 text-xs font-medium transition-colors ${
                    activeModeId === currentMode.id
                      ? 'border-[#f2f4f7] bg-[#f2f4f7] text-[#0e0f11]'
                      : 'border-[#2a2e35] bg-[#1c1f24] text-[#f2f4f7] hover:border-[#6b7280]'
                  }`}
                >
                  {activeModeId === currentMode.id ? 'Активный режим' : 'Сделать активным'}
                </button>
              </div>
            </div>

            {/* Hardware 7-button map + selected button action */}
            <section className="grid gap-6 xl:grid-cols-[340px_1fr]">
              <div className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
                <h2 className="mb-1 text-sm font-semibold text-[#f2f4f7]">Кнопки мини-пульта TL-X1</h2>
                <p className="mb-5 text-xs text-[#9aa2ae]">Выберите кнопку для настройки действия</p>
                <div className="mx-auto grid w-fit grid-cols-3 gap-3">
                  {[0, 1, 2, 3].map((r) =>
                    [0, 1, 2].map((c) => {
                      const slot = PHYSICAL_SLOTS.find((s) => s.row === r && s.col === c);
                      if (!slot) return <div key={`${r}-${c}`} />;
                      const evKey = config.keymap[slot.slot];
                      const isSel = selectedSlot === slot.slot;
                      const isBottom = slot.slot === 'power' || slot.slot === 'camera';
                      return (
                        <button
                          key={slot.slot}
                          type="button"
                          onClick={() => setSelectedSlot(slot.slot)}
                          className={`flex flex-col items-center justify-center border transition-colors ${
                            isBottom ? 'h-14 w-[78px] rounded-2xl' : 'h-[76px] w-[76px] rounded-full'
                          } ${
                            isSel
                              ? 'border-[#f2f4f7] bg-[#f2f4f7] text-[#0e0f11]'
                              : 'border-[#2a2e35] bg-[#1c1f24] text-[#f2f4f7] hover:border-[#6b7280]'
                          }`}
                        >
                          <span className="text-sm font-bold leading-none">{slot.glyph}</span>
                          <span
                            className={`mt-1.5 max-w-[66px] truncate text-[10px] ${
                              isSel ? 'text-[#0e0f11]/75' : 'text-[#9aa2ae]'
                            }`}
                          >
                            {actionSummary(currentMode.buttons[evKey] ?? 'none')}
                          </span>
                        </button>
                      );
                    })
                  )}
                </div>
              </div>

              <div className="flex flex-col justify-between gap-6 rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
                <div>
                  <div className="mb-1 text-xs font-mono text-[#9aa2ae]">{selectedEvKey}</div>
                  <h2 className="text-base font-semibold text-[#f2f4f7]">
                    Кнопка «{selectedSlotMeta.label}»
                  </h2>
                  <p className="mt-1 mb-4 text-xs text-[#9aa2ae]">
                    Назначенное действие для режима «{currentMode.name}». Изменения сразу попадают в{' '}
                    <span className="font-mono text-[#cbd2dc]">config.toml</span>.
                  </p>
                  <ActionEditor
                    value={currentMode.buttons[selectedEvKey] ?? 'none'}
                    modes={config.modes}
                    onChange={(raw) =>
                      updateCurrentMode((m) => ({
                        ...m,
                        buttons: { ...m.buttons, [selectedEvKey]: raw },
                      }))
                    }
                  />
                </div>

                {/* Global quick settings */}
                <div className="grid gap-4 border-t border-[#22262c] pt-5 sm:grid-cols-2 lg:grid-cols-3">
                  <div>
                    <label className="block text-xs text-[#9aa2ae]">Кнопка смены режима</label>
                    <select
                      value={config.settings.mode_button}
                      onChange={(e) => updateSetting('mode_button', e.target.value)}
                      className="mt-1 h-9 w-full rounded-md border border-[#2a2e35] bg-[#0e0f11] px-2.5 text-xs text-[#f2f4f7]"
                    >
                      <option value="">— выключено —</option>
                      {Object.entries(config.buttons).map(([k, lbl]) => (
                        <option key={k} value={k}>
                          {lbl} ({k})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-[#9aa2ae]">Удержание, мс</label>
                    <input
                      type="number"
                      min={250}
                      max={3000}
                      step={50}
                      value={config.settings.hold_ms}
                      onChange={(e) => updateSetting('hold_ms', Math.max(250, Math.min(3000, Number(e.target.value) || 700)))}
                      className="mt-1 h-9 w-full rounded-md border border-[#2a2e35] bg-[#0e0f11] px-2.5 font-mono text-xs tabular-nums text-[#f2f4f7]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-[#9aa2ae]">Чувствительность скролла</label>
                    <input
                      type="number"
                      min={0.001}
                      max={0.5}
                      step={0.005}
                      value={config.settings.scroll_sensitivity}
                      onChange={(e) => updateSetting('scroll_sensitivity', Math.max(0.001, Math.min(0.5, Number(e.target.value) || 0.04)))}
                      className="mt-1 h-9 w-full rounded-md border border-[#2a2e35] bg-[#0e0f11] px-2.5 font-mono text-xs tabular-nums text-[#f2f4f7]"
                    />
                  </div>
                  <label className="flex items-center gap-2 text-xs text-[#cbd2dc]">
                    <input
                      type="checkbox"
                      checked={config.settings.scroll_invert}
                      onChange={(e) => updateSetting('scroll_invert', e.target.checked)}
                      className="h-4 w-4 accent-[#f2f4f7]"
                    />
                    Инверсия скролла
                  </label>
                  <label className="flex items-center gap-2 text-xs text-[#cbd2dc]">
                    <input
                      type="checkbox"
                      checked={config.settings.touch_invert_x}
                      onChange={(e) => updateSetting('touch_invert_x', e.target.checked)}
                      className="h-4 w-4 accent-[#f2f4f7]"
                    />
                    Инверсия оси X
                  </label>
                  <label className="flex items-center gap-2 text-xs text-[#cbd2dc]">
                    <input
                      type="checkbox"
                      checked={config.settings.touch_invert_y}
                      onChange={(e) => updateSetting('touch_invert_y', e.target.checked)}
                      className="h-4 w-4 accent-[#f2f4f7]"
                    />
                    Инверсия оси Y
                  </label>
                </div>
              </div>
            </section>

            {/* Gestures editor */}
            <section className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
              <h2 className="mb-1 text-sm font-semibold text-[#f2f4f7]">Свайпы и касания</h2>
              <p className="mb-4 text-xs text-[#9aa2ae]">
                Единая раскладка жестов поверхности TL-X1 для текущего режима
              </p>
              <div className="divide-y divide-[#22262c]">
                {GESTURES.map((g) => (
                  <div key={g.key} className="grid items-center gap-3 py-3 md:grid-cols-[240px_1fr]">
                    <div>
                      <div className="text-sm text-[#f2f4f7]">{g.label}</div>
                      <div className="font-mono text-[11px] text-[#6b7280]">{g.key}</div>
                    </div>
                    <ActionEditor
                      value={currentMode.gestures[g.key] ?? 'none'}
                      modes={config.modes}
                      onChange={(raw) =>
                        updateCurrentMode((m) => ({
                          ...m,
                          gestures: { ...m.gestures, [g.key]: raw },
                        }))
                      }
                    />
                  </div>
                ))}
              </div>
            </section>

            {/* Live TOML preview */}
            <section className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
              <div className="mb-4 flex items-center justify-between gap-4">
                <div>
                  <h2 className="text-sm font-semibold text-[#f2f4f7]">
                    Предпросмотр общего config.toml
                  </h2>
                  <p className="text-xs text-[#9aa2ae]">
                    Совместим с Linux (~/.config/ring-remote/config.toml), Windows (%APPDATA%\ring-remote\config.toml) и Android
                  </p>
                </div>
                <button
                  type="button"
                  onClick={copyToml}
                  className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border border-[#2a2e35] bg-[#1c1f24] px-3 py-1.5 text-xs font-medium text-[#f2f4f7] hover:border-[#6b7280]"
                >
                  {copiedToml ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedToml ? 'Скопировано' : 'Копировать'}
                </button>
              </div>
              <pre className="max-h-72 overflow-auto rounded-lg border border-[#2a2e35] bg-[#0e0f11] p-4 font-mono text-xs leading-relaxed text-[#d7dde6]">
                {tomlText}
              </pre>
            </section>
          </div>
        </main>
      )}

      {tab === 'simulator' && (
        <SimulatorView
          config={config}
          activeModeId={activeModeId}
          onActivateMode={(id) => {
            setActiveModeId(id);
            const idx = config.modes.findIndex((m) => m.id === id);
            if (idx >= 0) setSelectedModeIdx(idx);
          }}
        />
      )}

      {tab === 'platforms' && <PlatformsView />}
      {tab === 'github' && <GithubCiView />}

      <footer className="border-t border-[#22262c] px-6 py-5 text-center text-xs text-[#6b7280]">
        TL-X1 Ring Remote · Управление миниатюрным Bluetooth-пультом TL-X1 · Linux / Windows / Android · MIT License
      </footer>
    </div>
  );
}
