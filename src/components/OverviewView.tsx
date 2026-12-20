import React, {useCallback, useEffect, useRef, useState} from 'react';
import {
  AlertTriangle,
  Battery,
  Bluetooth,
  Copy,
  Download,
  ExternalLink,
  Lock,
  Play,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  WifiOff,
} from 'lucide-react';
import type {
  AppProfile,
  EventLogEntry,
  OverviewCardId,
  RawSignalId,
  RingDevice,
  RingSlotId,
  TabId,
} from '../types/app.ts';
import {
  ACTION_OPTIONS,
  BOOSTY_URL,
  CARD_LABELS,
  PRO_PRICE_RUB,
  TLX1_SLOTS,
  isValidMac,
  normalizeMac,
} from '../lib/defaults.ts';
import {BOOSTY_CLIPBOARD_REMINDER} from '../lib/entitlement.ts';

interface OverviewViewProps {
  isPro: boolean;
  liteMode: boolean;
  showHints: boolean;
  cardOrder: OverviewCardId[];
  rings: Record<RingSlotId, RingDevice>;
  profiles: AppProfile[];
  activeProfile: AppProfile;
  eventLog: EventLogEntry[];
  onSelectProfile: (id: string) => void;
  onUpdateProfile: (patch: Partial<AppProfile>) => void;
  onUpdateSlotAction: (
    slot: keyof AppProfile['slotActions'],
    mode: 'tap' | 'hold',
    action: string,
  ) => void;
  onCreateProfile: () => void;
  onDuplicateProfile: () => void;
  onDeleteProfile: (id: string) => void;
  onToggleRingConnection: (slot: RingSlotId) => void;
  onSimulateMacMismatch: (slot: RingSlotId) => void;
  onRebindRingMac: (slot: RingSlotId, newMac: string) => void;
  onDismissMismatch: (slot: RingSlotId) => void;
  onUpdateRingMac: (slot: RingSlotId, nextMac: string) => void;
  onTriggerSignalPulse: (slot: RingSlotId, rawSignal: RawSignalId, label: string) => void;
  onExportJson: () => void;
  onExportToml: () => void;
  onImportJsonText: (raw: string) => void;
  onNavigateTab: (tab: TabId) => void;
  onCopyCodeAndOpenBoosty: () => Promise<void>;
  onClearLog: () => void;
}

function actionLabel(value: string): string {
  return ACTION_OPTIONS.find((opt) => opt.value === value)?.label ?? value;
}

export function OverviewView({
  isPro,
  liteMode,
  showHints,
  cardOrder,
  rings,
  profiles,
  activeProfile,
  eventLog,
  onSelectProfile,
  onUpdateProfile,
  onUpdateSlotAction,
  onCreateProfile,
  onDuplicateProfile,
  onDeleteProfile,
  onToggleRingConnection,
  onSimulateMacMismatch,
  onRebindRingMac,
  onDismissMismatch,
  onUpdateRingMac,
  onTriggerSignalPulse,
  onExportJson,
  onExportToml,
  onImportJsonText,
  onNavigateTab,
  onCopyCodeAndOpenBoosty,
  onClearLog,
}: OverviewViewProps) {
  const [selectedSlot, setSelectedSlot] = useState<keyof AppProfile['slotActions']>('up');
  const [pulseSlot, setPulseSlot] = useState<string | null>(null);
  const [logFilter, setLogFilter] = useState<'all' | 'ring1' | 'ring2' | 'system'>('all');
  const [editingMacSlot, setEditingMacSlot] = useState<RingSlotId | null>(null);
  const [macDraft, setMacDraft] = useState('');
  const [macError, setMacError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const lastPadAtRef = useRef<Record<string, number>>({});

  const selectedSlotMeta = TLX1_SLOTS.find((s) => s.id === selectedSlot) ?? TLX1_SLOTS[0];
  const selectedBinding = activeProfile.slotActions[selectedSlot];

  const handleTestPadButton = useCallback(
    (slot: keyof AppProfile['slotActions'], rawSignal: RawSignalId, label: string) => {
      const now = Date.now();
      const prev = lastPadAtRef.current[slot] ?? 0;
      if (now - prev < Math.max(0, activeProfile.debounceMs)) return;
      lastPadAtRef.current[slot] = now;
      setSelectedSlot(slot);
      setPulseSlot(slot);
      onTriggerSignalPulse(
        'ring1',
        rawSignal,
        `${label} → ${actionLabel(activeProfile.slotActions[slot].tap)}`,
      );
      window.setTimeout(() => {
        setPulseSlot((curr) => (curr === slot ? null : curr));
      }, 240);
    },
    [activeProfile.debounceMs, activeProfile.slotActions, onTriggerSignalPulse],
  );

  // Real minimal quick-mapping router: keyboard shortcuts drive Ring #1 TL-X1 slots on Overview.
  useEffect(() => {
    const keyMap: Record<string, keyof AppProfile['slotActions']> = {
      ArrowUp: 'up',
      ArrowDown: 'down',
      ArrowLeft: 'left',
      ArrowRight: 'right',
      Enter: 'center',
      KeyP: 'power',
      KeyC: 'camera',
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || tag === 'BUTTON') return;
      const slot = keyMap[e.code];
      if (!slot) return;
      const meta = TLX1_SLOTS.find((s) => s.id === slot);
      if (!meta) return;
      e.preventDefault();
      handleTestPadButton(slot, meta.rawSignal, meta.label);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleTestPadButton]);

  const handleMacSave = (slot: RingSlotId) => {
    const clean = normalizeMac(macDraft);
    if (!isValidMac(clean)) {
      setMacError('Формат MAC: XX:XX:XX:XX:XX:XX');
      return;
    }
    const otherSlot: RingSlotId = slot === 'ring1' ? 'ring2' : 'ring1';
    if (normalizeMac(rings[otherSlot].mac) === clean) {
      setMacError('Этот MAC уже занят другим кольцом.');
      return;
    }
    onUpdateRingMac(slot, clean);
    setEditingMacSlot(null);
    setMacError(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        onImportJsonText(reader.result);
      }
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  // Lite UI mode: minimal surface showing only connection status, active profile, and quick test.
  if (liteMode) {
    const r1 = rings.ring1;
    const r2 = rings.ring2;
    return (
      <div className="space-y-4 max-w-3xl mx-auto">
        <section className="wn-panel space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                Упрощённый режим (Lite UI)
              </h2>
              <p className="text-xs wn-muted">
                Только статус подключения, активный профиль и быстрый тест кнопок.
              </p>
            </div>
            <span className="text-xs wn-tabular" style={{color: isPro ? 'var(--wn-ok)' : 'var(--wn-muted)'}}>
              {isPro ? 'PRO АКТИВЕН' : 'STANDARD'}
            </span>
          </div>

          <div className="grid sm:grid-cols-2 gap-3">
            {([r1, r2] as RingDevice[]).map((ring) => (
              <div key={ring.slot} className="wn-sub p-3.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className="w-2 h-2 rounded-full shrink-0"
                      style={{
                        backgroundColor: ring.connected ? 'var(--wn-ok)' : 'var(--wn-err)',
                      }}
                    />
                    <span className="text-sm font-semibold truncate">{ring.name}</span>
                  </div>
                  <div className="text-xs wn-muted wn-tabular mt-1">{ring.mac}</div>
                </div>
                <button
                  type="button"
                  className="wn-btn text-xs py-1.5 px-2.5"
                  onClick={() => onToggleRingConnection(ring.slot)}
                >
                  {ring.connected ? 'Отключить' : 'Подключить'}
                </button>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <label className="text-xs wn-muted" htmlFor="lite-profile-select">
              Активный профиль
            </label>
            <select
              id="lite-profile-select"
              className="wn-input flex-1 min-w-[200px]"
              value={activeProfile.id}
              onChange={(e) => {
                if (!isPro && e.target.value !== profiles[0].id) {
                  onNavigateTab('pro');
                  return;
                }
                onSelectProfile(e.target.value);
              }}
            >
              {profiles.map((p, idx) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {!isPro && idx > 0 ? ' (Pro)' : ''}
                </option>
              ))}
            </select>
          </div>

          <div className="pt-2 border-t wn-divider flex flex-wrap gap-2">
            {TLX1_SLOTS.map((slot) => (
              <button
                key={slot.id}
                type="button"
                className="wn-btn"
                onClick={() => handleTestPadButton(slot.id, slot.rawSignal, slot.label)}
              >
                <span className="wn-tabular">{slot.glyph}</span>
                <span>{slot.label}</span>
              </button>
            ))}
          </div>
        </section>

        {!isPro ? (
          <div className="wn-panel space-y-2.5 py-3.5">
            <div className="flex items-start gap-2 text-xs font-medium">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" style={{color: 'var(--wn-warn)'}} />
              <span>{BOOSTY_CLIPBOARD_REMINDER}</span>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs wn-muted">
                2 кольца, геймпад по MAC и мультипрофили доступны в Pro.
              </span>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="wn-btn wn-btn-primary text-xs"
                  onClick={() => void onCopyCodeAndOpenBoosty()}
                >
                  Открыть Pro за {PRO_PRICE_RUB} ₽
                  <ExternalLink className="w-3.5 h-3.5" />
                </button>
                <button type="button" className="wn-btn text-xs" onClick={() => onNavigateTab('pro')}>
                  Ввести код
                </button>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    );
  }

  const filteredLog = eventLog.filter((item) => {
    if (logFilter === 'all') return true;
    return item.source === logFilter;
  });

  const renderCard = (cardId: OverviewCardId) => {
    switch (cardId) {
      case 'devices':
        return (
          <section key="devices" className="wn-panel space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bluetooth className="w-4 h-4 shrink-0" />
                <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                  {CARD_LABELS.devices}
                </h2>
              </div>
              <div className="text-xs wn-muted wn-tabular">
                Активно: {Object.values(rings).filter((r) => r.connected).length} / 2
              </div>
            </div>

            {showHints ? (
              <p className="text-xs wn-muted leading-relaxed">
                Каждое кольцо привязывается к своему MAC-адресу. При отключении второго кольца в Pro
                срабатывает резервный режим работы на одном кольце.
              </p>
            ) : null}

            <div className="grid md:grid-cols-2 gap-3">
              {(['ring1', 'ring2'] as RingSlotId[]).map((slot) => {
                const ring = rings[slot];
                const isSecondLocked = slot === 'ring2' && !isPro;
                return (
                  <div
                    key={slot}
                    className="wn-sub p-4 space-y-3"
                    style={
                      ring.mismatchMac ? {borderColor: 'var(--wn-warn)'} : undefined
                    }
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span
                            className="w-2 h-2 rounded-full shrink-0"
                            style={{
                              backgroundColor: isSecondLocked
                                ? 'var(--wn-muted)'
                                : ring.connected
                                  ? 'var(--wn-ok)'
                                  : 'var(--wn-err)',
                            }}
                          />
                          <h3 className="text-sm font-semibold truncate">{ring.label}</h3>
                        </div>
                        <div className="text-xs wn-muted mt-0.5 flex items-center gap-3 wn-tabular">
                          <span>{ring.name}</span>
                          <span className="inline-flex items-center gap-1">
                            <Battery className="w-3.5 h-3.5" />
                            {ring.battery}%
                          </span>
                        </div>
                      </div>
                      {isSecondLocked ? (
                        <button
                          type="button"
                          className="wn-btn text-xs py-1 px-2.5"
                          onClick={() => onNavigateTab('pro')}
                        >
                          <Lock className="w-3 h-3" />
                          Pro
                        </button>
                      ) : (
                        <span
                          className="text-xs font-medium shrink-0"
                          style={{
                            color: ring.connected ? 'var(--wn-ok)' : 'var(--wn-err)',
                          }}
                        >
                          {ring.connected ? 'Подключено' : 'Отключено'}
                        </span>
                      )}
                    </div>

                    <div className="space-y-1.5">
                      <div className="text-[11px] uppercase tracking-wider wn-muted">
                        MAC-адрес привязки
                      </div>
                      {editingMacSlot === slot ? (
                        <div className="space-y-1.5">
                          <div className="flex gap-2">
                            <input
                              type="text"
                              value={macDraft}
                              onChange={(e) => {
                                setMacDraft(e.target.value);
                                setMacError(null);
                              }}
                              className="wn-input wn-tabular flex-1 min-w-0 text-xs py-1.5"
                              placeholder="A4:C1:38:7A:10:01"
                              aria-label="Новый MAC-адрес"
                            />
                            <button
                              type="button"
                              className="wn-btn wn-btn-primary text-xs py-1.5"
                              onClick={() => handleMacSave(slot)}
                            >
                              Сохранить
                            </button>
                            <button
                              type="button"
                              className="wn-btn text-xs py-1.5"
                              onClick={() => {
                                setEditingMacSlot(null);
                                setMacError(null);
                              }}
                            >
                              Отмена
                            </button>
                          </div>
                          {macError ? (
                            <div className="text-xs" style={{color: 'var(--wn-err)'}}>
                              {macError}
                            </div>
                          ) : null}
                        </div>
                      ) : (
                        <div className="flex items-center justify-between gap-2">
                          <code className="text-xs wn-tabular font-medium">{ring.mac}</code>
                          {!isSecondLocked ? (
                            <button
                              type="button"
                              className="wn-btn-ghost text-xs px-2 py-1 rounded cursor-pointer"
                              onClick={() => {
                                setEditingMacSlot(slot);
                                setMacDraft(ring.mac);
                                setMacError(null);
                              }}
                            >
                              Изменить
                            </button>
                          ) : null}
                        </div>
                      )}
                    </div>

                    {ring.mismatchMac ? (
                      <div
                        className="p-2.5 rounded text-xs space-y-2 border"
                        style={{borderColor: 'var(--wn-warn)'}}
                      >
                        <div className="flex items-start gap-2">
                          <AlertTriangle
                            className="w-4 h-4 shrink-0 mt-0.5"
                            style={{color: 'var(--wn-warn)'}}
                          />
                          <div>
                            <div className="font-semibold">Обнаружена смена MAC при переподключении</div>
                            <div className="wn-muted wn-tabular">
                              Ожидался {ring.expectedMac}, получен {ring.mismatchMac}.
                            </div>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            className="wn-btn wn-btn-primary text-xs py-1 px-2.5"
                            onClick={() => onRebindRingMac(slot, ring.mismatchMac!)}
                          >
                            <RefreshCw className="w-3 h-3" />
                            Перепривязать в 1 клик
                          </button>
                          <button
                            type="button"
                            className="wn-btn text-xs py-1 px-2.5"
                            onClick={() => onDismissMismatch(slot)}
                          >
                            Игнорировать
                          </button>
                        </div>
                      </div>
                    ) : null}

                    {!isSecondLocked ? (
                      <div className="flex flex-wrap gap-2 pt-1">
                        <button
                          type="button"
                          className="wn-btn text-xs py-1.5 px-2.5"
                          onClick={() => onToggleRingConnection(slot)}
                        >
                          {ring.connected ? (
                            <>
                              <WifiOff className="w-3.5 h-3.5" />
                              Отключить
                            </>
                          ) : (
                            <>
                              <Bluetooth className="w-3.5 h-3.5" />
                              Подключить
                            </>
                          )}
                        </button>
                        <button
                          type="button"
                          className="wn-btn text-xs py-1.5 px-2.5"
                          onClick={() => onSimulateMacMismatch(slot)}
                        >
                          Тест смены MAC
                        </button>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>

            {isPro && !rings.ring2.connected && activeProfile.singleRingFallback ? (
              <div
                className="wn-sub p-3 flex items-center gap-2.5 text-xs"
                style={{borderColor: 'var(--wn-warn)'}}
              >
                <AlertTriangle className="w-4 h-4 shrink-0" style={{color: 'var(--wn-warn)'}} />
                <span>
                  Кольцо №2 отключено — активен резервный режим на 1 кольце: удержание на кольце №1
                  дополнительно дублирует кнопку A.
                </span>
              </div>
            ) : null}
          </section>
        );

      case 'profile':
        return (
          <section key="profile" className="wn-panel space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                {CARD_LABELS.profile}
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="wn-btn text-xs py-1.5 px-2.5"
                  onClick={onExportToml}
                >
                  <Download className="w-3.5 h-3.5" />
                  TOML (TL-X1)
                </button>
                <button
                  type="button"
                  className="wn-btn text-xs py-1.5 px-2.5"
                  disabled={!isPro}
                  onClick={onExportJson}
                  title={isPro ? 'Экспорт JSON' : 'Доступно в Pro'}
                >
                  <Download className="w-3.5 h-3.5" />
                  Экспорт JSON
                </button>
                <button
                  type="button"
                  className="wn-btn text-xs py-1.5 px-2.5"
                  disabled={!isPro}
                  onClick={() => fileInputRef.current?.click()}
                  title={isPro ? 'Импорт JSON' : 'Доступно в Pro'}
                >
                  <Upload className="w-3.5 h-3.5" />
                  Импорт JSON
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="application/json,.json"
                  className="hidden"
                  onChange={handleFileChange}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {profiles.map((prof, idx) => {
                const locked = !isPro && idx > 0;
                const active = prof.id === activeProfile.id;
                return (
                  <button
                    key={prof.id}
                    type="button"
                    className={`wn-btn text-xs py-1.5 px-3 ${active ? 'wn-btn-primary' : ''}`}
                    onClick={() => {
                      if (locked) {
                        onNavigateTab('pro');
                        return;
                      }
                      onSelectProfile(prof.id);
                    }}
                  >
                    {locked ? <Lock className="w-3 h-3" /> : null}
                    {prof.name}
                  </button>
                );
              })}

              {isPro ? (
                <>
                  <button
                    type="button"
                    className="wn-btn text-xs py-1.5 px-2.5"
                    onClick={onCreateProfile}
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Новый
                  </button>
                  <button
                    type="button"
                    className="wn-btn text-xs py-1.5 px-2.5"
                    onClick={onDuplicateProfile}
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Копия
                  </button>
                  {profiles.length > 1 ? (
                    <button
                      type="button"
                      className="wn-btn text-xs py-1.5 px-2.5"
                      onClick={() => onDeleteProfile(activeProfile.id)}
                      aria-label="Удалить активный профиль"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  ) : null}
                </>
              ) : null}
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
              <label className="wn-sub p-3 space-y-1.5 block">
                <div className="flex justify-between text-xs">
                  <span className="wn-muted">Удержание</span>
                  <span className="wn-tabular font-medium">{activeProfile.holdMs} мс</span>
                </div>
                <input
                  type="range"
                  min={250}
                  max={2000}
                  step={50}
                  disabled={!isPro}
                  value={activeProfile.holdMs}
                  onChange={(e) => onUpdateProfile({holdMs: Number(e.target.value)})}
                  className="w-full accent-[var(--wn-accent)]"
                />
              </label>

              <label className="wn-sub p-3 space-y-1.5 block">
                <div className="flex justify-between text-xs">
                  <span className="wn-muted">Антидребезг</span>
                  <span className="wn-tabular font-medium">{activeProfile.debounceMs} мс</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={180}
                  step={5}
                  disabled={!isPro}
                  value={activeProfile.debounceMs}
                  onChange={(e) => onUpdateProfile({debounceMs: Number(e.target.value)})}
                  className="w-full accent-[var(--wn-accent)]"
                />
              </label>

              <label className="wn-sub p-3 space-y-1.5 block">
                <div className="flex justify-between text-xs">
                  <span className="wn-muted">Порог HID</span>
                  <span className="wn-tabular font-medium">{activeProfile.threshold}</span>
                </div>
                <input
                  type="range"
                  min={10}
                  max={150}
                  step={5}
                  disabled={!isPro}
                  value={activeProfile.threshold}
                  onChange={(e) => onUpdateProfile({threshold: Number(e.target.value)})}
                  className="w-full accent-[var(--wn-accent)]"
                />
              </label>

              <label className="wn-sub p-3 space-y-1.5 block">
                <div className="flex justify-between text-xs">
                  <span className="wn-muted">Мёртвая зона</span>
                  <span className="wn-tabular font-medium">{activeProfile.deadZone}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={50}
                  step={2}
                  disabled={!isPro}
                  value={activeProfile.deadZone}
                  onChange={(e) => onUpdateProfile({deadZone: Number(e.target.value)})}
                  className="w-full accent-[var(--wn-accent)]"
                />
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={activeProfile.invertX}
                  disabled={!isPro}
                  onChange={(e) => onUpdateProfile({invertX: e.target.checked})}
                  className="accent-[var(--wn-accent)]"
                />
                <span>Инвертировать ось X</span>
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={activeProfile.invertY}
                  disabled={!isPro}
                  onChange={(e) => onUpdateProfile({invertY: e.target.checked})}
                  className="accent-[var(--wn-accent)]"
                />
                <span>Инвертировать ось Y</span>
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={activeProfile.singleRingFallback}
                  disabled={!isPro}
                  onChange={(e) => onUpdateProfile({singleRingFallback: e.target.checked})}
                  className="accent-[var(--wn-accent)]"
                />
                <span>Фолбэк на 1 кольцо при потере №2</span>
              </label>
              {!isPro ? (
                <button
                  type="button"
                  className="text-xs underline underline-offset-4 cursor-pointer ml-auto"
                  style={{color: 'var(--wn-muted)'}}
                  onClick={() => onNavigateTab('pro')}
                >
                  Тонкие пороги, профили и JSON-экспорт открываются в Pro ({PRO_PRICE_RUB} ₽)
                </button>
              ) : null}
            </div>
          </section>
        );

      case 'pad':
        return (
          <section key="pad" className="wn-panel space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                  {CARD_LABELS.pad}
                </h2>
                {showHints ? (
                  <p className="text-xs wn-muted mt-0.5">
                    Нажатие срабатывает мгновенно. Удержание вызывает вторичное действие из меню.
                  </p>
                ) : null}
              </div>
              <span className="text-xs wn-muted wn-tabular">
                Режим: {activeProfile.name}
              </span>
            </div>

            <div className="grid lg:grid-cols-[minmax(0,300px)_1fr] gap-5 items-start">
              {/* Interactive 7-button TL-X1 physical pad */}
              <div className="wn-sub p-4 grid grid-cols-3 gap-2.5 justify-items-center max-w-[300px] w-full mx-auto">
                <div />
                {(['up'] as const).map((id) => {
                  const meta = TLX1_SLOTS.find((s) => s.id === id)!;
                  const active = selectedSlot === id || pulseSlot === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => handleTestPadButton(id, meta.rawSignal, meta.label)}
                      className={`wn-btn flex-col w-20 h-16 p-1 text-center ${active ? 'wn-btn-primary' : ''}`}
                    >
                      <span className="text-base leading-none">{meta.glyph}</span>
                      <span className="text-[10px] opacity-80 truncate max-w-[70px]">
                        {actionLabel(activeProfile.slotActions[id].tap).split(':')[0]}
                      </span>
                    </button>
                  );
                })}
                <div />

                {(['left', 'center', 'right'] as const).map((id) => {
                  const meta = TLX1_SLOTS.find((s) => s.id === id)!;
                  const active = selectedSlot === id || pulseSlot === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => handleTestPadButton(id, meta.rawSignal, meta.label)}
                      className={`wn-btn flex-col w-20 h-16 p-1 text-center ${id === 'center' ? 'rounded-full' : ''} ${active ? 'wn-btn-primary' : ''}`}
                    >
                      <span className="text-base leading-none">{meta.glyph}</span>
                      <span className="text-[10px] opacity-80 truncate max-w-[70px]">
                        {actionLabel(activeProfile.slotActions[id].tap).split(':')[0]}
                      </span>
                    </button>
                  );
                })}

                <div />
                {(['down'] as const).map((id) => {
                  const meta = TLX1_SLOTS.find((s) => s.id === id)!;
                  const active = selectedSlot === id || pulseSlot === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => handleTestPadButton(id, meta.rawSignal, meta.label)}
                      className={`wn-btn flex-col w-20 h-16 p-1 text-center ${active ? 'wn-btn-primary' : ''}`}
                    >
                      <span className="text-base leading-none">{meta.glyph}</span>
                      <span className="text-[10px] opacity-80 truncate max-w-[70px]">
                        {actionLabel(activeProfile.slotActions[id].tap).split(':')[0]}
                      </span>
                    </button>
                  );
                })}
                <div />

                {(['power'] as const).map((id) => {
                  const meta = TLX1_SLOTS.find((s) => s.id === id)!;
                  const active = selectedSlot === id || pulseSlot === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => handleTestPadButton(id, meta.rawSignal, meta.label)}
                      className={`wn-btn flex-col w-20 h-14 p-1 mt-1 text-center ${active ? 'wn-btn-primary' : ''}`}
                    >
                      <span className="text-sm leading-none">{meta.glyph}</span>
                      <span className="text-[10px] opacity-80">{meta.label}</span>
                    </button>
                  );
                })}
                <div />
                {(['camera'] as const).map((id) => {
                  const meta = TLX1_SLOTS.find((s) => s.id === id)!;
                  const active = selectedSlot === id || pulseSlot === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => handleTestPadButton(id, meta.rawSignal, meta.label)}
                      className={`wn-btn flex-col w-20 h-14 p-1 mt-1 text-center ${active ? 'wn-btn-primary' : ''}`}
                    >
                      <span className="text-xs leading-none wn-tabular">{meta.glyph}</span>
                      <span className="text-[10px] opacity-80">{meta.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* Action binding editor for selected slot */}
              <div className="wn-sub p-4 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold">
                      Кнопка {selectedSlotMeta.glyph} {selectedSlotMeta.label}
                    </div>
                    <div className="text-xs wn-muted wn-tabular">{selectedSlotMeta.evKey}</div>
                  </div>
                  <button
                    type="button"
                    className="wn-btn text-xs py-1.5"
                    onClick={() =>
                      handleTestPadButton(
                        selectedSlotMeta.id,
                        selectedSlotMeta.rawSignal,
                        selectedSlotMeta.label,
                      )
                    }
                  >
                    <Play className="w-3.5 h-3.5" />
                    Проверить нажатие
                  </button>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  <label className="space-y-1.5 block">
                    <span className="text-xs wn-muted">Обычное нажатие (мгновенно)</span>
                    <select
                      className="wn-input w-full"
                      value={selectedBinding.tap}
                      onChange={(e) => onUpdateSlotAction(selectedSlot, 'tap', e.target.value)}
                    >
                      {ACTION_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="space-y-1.5 block">
                    <span className="text-xs wn-muted">
                      Удержание ({activeProfile.holdMs} мс)
                    </span>
                    <select
                      className="wn-input w-full"
                      value={selectedBinding.hold}
                      onChange={(e) => onUpdateSlotAction(selectedSlot, 'hold', e.target.value)}
                    >
                      {ACTION_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="pt-2 border-t wn-divider text-xs wn-muted flex flex-wrap items-center justify-between gap-2">
                  <span>
                    Идентификатор: <code className="wn-tabular">{selectedSlotMeta.rawSignal}</code>
                  </span>
                  <button
                    type="button"
                    className="underline underline-offset-4 cursor-pointer"
                    onClick={() => onNavigateTab('calibration')}
                  >
                    Открыть калибровку двух колец →
                  </button>
                </div>
              </div>
            </div>
          </section>
        );

      case 'support':
        return (
          <section key="support" className="wn-panel space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1 max-w-xl">
                <h2 className="text-sm font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                  {isPro
                    ? 'Спасибо за поддержку WeaveNode Lab (Pro активен)'
                    : `Поддержка проекта WeaveNode Lab · Pro за ${PRO_PRICE_RUB} ₽`}
                </h2>
                <p className="text-xs wn-muted leading-relaxed">
                  {isPro
                    ? 'Вам доступны два кольца с маршрутизацией по MAC, мастер калибровки, несколько профилей и полная кастомизация интерфейса.'
                    : 'Standard бесплатен навсегда (1 кольцо, быстрый маппинг, пресеты тем, Lite UI). Поддержка на Boosty открывает 2 кольца как один виртуальный геймпад, профили и тонкую настройку.'}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {!isPro ? (
                  <button
                    type="button"
                    className="wn-btn wn-btn-primary text-xs"
                    onClick={() => void onCopyCodeAndOpenBoosty()}
                  >
                    Открыть Pro за {PRO_PRICE_RUB} ₽
                    <ExternalLink className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <a
                    href={BOOSTY_URL}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="wn-btn text-xs"
                  >
                    Boosty
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                )}
                <button
                  type="button"
                  className="wn-btn text-xs"
                  onClick={() => onNavigateTab('pro')}
                >
                  {isPro ? 'Управление доступом' : 'Активировать код'}
                </button>
              </div>
            </div>
            {!isPro ? (
              <div
                className="wn-sub p-3 flex items-center gap-2 text-xs font-medium"
                style={{borderColor: 'var(--wn-warn)'}}
              >
                <AlertTriangle className="w-4 h-4 shrink-0" style={{color: 'var(--wn-warn)'}} />
                <span>{BOOSTY_CLIPBOARD_REMINDER}</span>
              </div>
            ) : null}
          </section>
        );

      case 'events':
        return (
          <section key="events" className="wn-panel space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                {CARD_LABELS.events}
              </h2>
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    ['all', 'Все'],
                    ['ring1', 'Кольцо №1'],
                    ['ring2', 'Кольцо №2'],
                    ['system', 'Система'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    className={`wn-btn text-xs py-1 px-2.5 ${logFilter === key ? 'wn-btn-primary' : 'wn-btn-ghost'}`}
                    onClick={() => setLogFilter(key)}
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
              <div className="wn-sub p-4 text-xs wn-muted">
                Событий пока нет. Нажмите любую кнопку пульта TL-X1 выше или перейдите в «Геймпад».
              </div>
            ) : (
              <div className="divide-y wn-divider max-h-56 overflow-y-auto">
                {filteredLog.slice(0, 18).map((entry) => (
                  <div
                    key={entry.id}
                    className="py-2 flex items-baseline justify-between gap-3 text-xs"
                  >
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
                    <span className="wn-muted wn-tabular shrink-0 text-[11px] uppercase">
                      {entry.source}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        );

      default:
        return null;
    }
  };

  return (
    <div className="space-y-[var(--wn-gap)]">
      {cardOrder.map((cardId) => renderCard(cardId))}
    </div>
  );
}
