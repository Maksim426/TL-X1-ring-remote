import React, {useMemo, useState} from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Lock,
  Radio,
  RotateCcw,
  SkipForward,
  Trash2,
} from 'lucide-react';
import type {
  AppProfile,
  CalibrationEntry,
  GamepadBinding,
  GamepadControlId,
  RawSignalId,
  RingDevice,
  RingSlotId,
  TabId,
} from '../types/app.ts';
import {
  GAMEPAD_CONTROLS,
  PRO_PRICE_RUB,
  RAW_SIGNALS,
  RAW_SIGNAL_MAP,
  isValidMac,
  normalizeMac,
} from '../lib/defaults.ts';

interface CalibrationWizardProps {
  isPro: boolean;
  showHints: boolean;
  rings: Record<RingSlotId, RingDevice>;
  calibrations: CalibrationEntry[];
  activeProfile: AppProfile;
  onUpdateRingMac: (slot: RingSlotId, nextMac: string) => void;
  onRecordCalibration: (slot: RingSlotId, mac: string, rawSignal: RawSignalId) => void;
  onClearSlotCalibrations: (slot: RingSlotId) => void;
  onUpdateGamepadBinding: (
    mac: string,
    rawSignal: RawSignalId,
    control: GamepadControlId,
  ) => void;
  onRemoveGamepadBinding: (mac: string, rawSignal: RawSignalId) => void;
  onResetDefaultBindings: () => void;
  onNavigateTab: (tab: TabId) => void;
  onNotify: (kind: 'info' | 'success' | 'warning' | 'error', title: string, detail?: string) => void;
}

export function CalibrationWizard({
  isPro,
  showHints,
  rings,
  calibrations,
  activeProfile,
  onUpdateRingMac,
  onRecordCalibration,
  onClearSlotCalibrations,
  onUpdateGamepadBinding,
  onRemoveGamepadBinding,
  onResetDefaultBindings,
  onNavigateTab,
  onNotify,
}: CalibrationWizardProps) {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [macDraft1, setMacDraft1] = useState(rings.ring1.mac);
  const [macDraft2, setMacDraft2] = useState(rings.ring2.mac);
  const [duplicateWarning, setDuplicateWarning] = useState<string | null>(null);
  const [signalCursor, setSignalCursor] = useState<number>(0);

  const ring1Mac = normalizeMac(rings.ring1.mac);
  const ring2Mac = normalizeMac(rings.ring2.mac);

  const capturedForSlot = (slot: RingSlotId) =>
    new Set(calibrations.filter((c) => c.slot === slot).map((c) => c.rawSignal));

  const ring1Captured = useMemo(() => capturedForSlot('ring1'), [calibrations]);
  const ring2Captured = useMemo(() => capturedForSlot('ring2'), [calibrations]);

  const currentSignal = RAW_SIGNALS[signalCursor % RAW_SIGNALS.length];

  const getBinding = (mac: string, rawSignal: RawSignalId): GamepadBinding | undefined => {
    const norm = normalizeMac(mac);
    return activeProfile.gamepadBindings.find(
      (b) => normalizeMac(b.mac) === norm && b.rawSignal === rawSignal,
    );
  };

  if (!isPro) {
    return (
      <section className="wn-panel max-w-2xl mx-auto space-y-4">
        <div className="flex items-start gap-3">
          <Lock className="w-5 h-5 mt-0.5 shrink-0" />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Калибровка двух колец (Pro)
            </h2>
            <p className="text-sm wn-muted leading-relaxed">
              Пошаговый мастер привязывает каждое кольцо по его MAC-адресу и маршрутизирует
              одинаковые жесты с разных колец на разные кнопки одного виртуального геймпада.
            </p>
          </div>
        </div>
        <div className="wn-sub p-4 grid sm:grid-cols-3 gap-3 text-xs">
          <div>
            <div className="font-semibold">Шаг 1 · Кольцо №1</div>
            <div className="wn-muted mt-0.5">Фиксация MAC_1 и захват сырых сигналов</div>
          </div>
          <div>
            <div className="font-semibold">Шаг 2 · Кольцо №2</div>
            <div className="wn-muted mt-0.5">Фиксация MAC_2 с защитой от дубликата</div>
          </div>
          <div>
            <div className="font-semibold">Шаг 3 · Матрица кнопок</div>
            <div className="wn-muted mt-0.5">(MAC, сигнал) → D-Pad / A / B / X / Y / LT / RT</div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            className="wn-btn wn-btn-primary"
            onClick={() => onNavigateTab('pro')}
          >
            Открыть Pro за {PRO_PRICE_RUB} ₽
          </button>
          <button type="button" className="wn-btn" onClick={() => onNavigateTab('overview')}>
            Назад к обзору
          </button>
        </div>
      </section>
    );
  }

  const handleLockMac = (slot: RingSlotId, draft: string) => {
    const clean = normalizeMac(draft);
    if (!isValidMac(clean)) {
      onNotify('error', 'Некорректный MAC-адрес', 'Используйте формат XX:XX:XX:XX:XX:XX.');
      return;
    }
    const otherMac = slot === 'ring1' ? ring2Mac : ring1Mac;
    if (clean === otherMac) {
      setDuplicateWarning(
        `MAC ${clean} уже закреплён за ${slot === 'ring1' ? 'кольцом №2' : 'кольцом №1'}. Два разных кольца не могут делить один MAC.`,
      );
      onNotify('warning', 'Дубликат MAC-адреса', 'Укажите уникальный адрес для второго кольца.');
      return;
    }
    setDuplicateWarning(null);
    onUpdateRingMac(slot, clean);
    onNotify('success', 'MAC зафиксирован', `${slot === 'ring1' ? 'Кольцо №1' : 'Кольцо №2'}: ${clean}`);
  };

  const handleCaptureSignal = (slot: RingSlotId, rawSignal: RawSignalId) => {
    const mac = slot === 'ring1' ? ring1Mac : ring2Mac;
    onRecordCalibration(slot, mac, rawSignal);
    if (signalCursor < RAW_SIGNALS.length - 1) {
      setSignalCursor((c) => c + 1);
    }
  };

  const handleWebBluetoothScan = async (slot: RingSlotId) => {
    const nav = navigator as Navigator & {
      bluetooth?: {
        requestDevice: (opts: {acceptAllDevices: boolean}) => Promise<{name?: string; id?: string}>;
      };
    };
    if (!nav.bluetooth) {
      onNotify(
        'info',
        'Web Bluetooth недоступен в этом браузере',
        'Введите MAC вручную или используйте десктопный сервис TL-X1 для автоопределения.',
      );
      return;
    }
    try {
      const device = await nav.bluetooth.requestDevice({acceptAllDevices: true});
      onNotify(
        'success',
        `Устройство выбрано: ${device.name || 'Bluetooth Ring'}`,
        'Браузер скрывает реальный MAC в целях приватности — при необходимости уточните MAC ниже.',
      );
      if (slot === 'ring1') setMacDraft1(rings.ring1.mac);
      if (slot === 'ring2') setMacDraft2(rings.ring2.mac);
    } catch {
      onNotify('info', 'Сканирование Bluetooth отменено');
    }
  };

  const renderRingStep = (slot: RingSlotId) => {
    const isFirst = slot === 'ring1';
    const captured = isFirst ? ring1Captured : ring2Captured;
    const macDraft = isFirst ? macDraft1 : macDraft2;
    const setMacDraft = isFirst ? setMacDraft1 : setMacDraft2;
    const activeMac = isFirst ? ring1Mac : ring2Mac;

    return (
      <div className="space-y-4">
        <div className="wn-sub p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold">
                {isFirst ? 'Шаг 1. Фиксация кольца №1 (Левая рука)' : 'Шаг 2. Фиксация кольца №2 (Правая рука)'}
              </h3>
              <p className="text-xs wn-muted">
                Закрепите уникальный Bluetooth MAC и по очереди запишите сырые сигналы.
              </p>
            </div>
            <span className="text-xs wn-tabular font-medium">
              Записано: {captured.size} / {RAW_SIGNALS.length}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={macDraft}
              onChange={(e) => {
                setMacDraft(e.target.value);
                setDuplicateWarning(null);
              }}
              className="wn-input wn-tabular flex-1 min-w-[200px]"
              placeholder="A4:C1:38:7A:10:01"
              aria-label={`MAC-адрес для ${isFirst ? 'кольца №1' : 'кольца №2'}`}
            />
            <button
              type="button"
              className="wn-btn wn-btn-primary"
              onClick={() => handleLockMac(slot, macDraft)}
            >
              Зафиксировать MAC
            </button>
            <button
              type="button"
              className="wn-btn"
              onClick={() => void handleWebBluetoothScan(slot)}
            >
              <Radio className="w-4 h-4" />
              Найти BT
            </button>
          </div>

          {duplicateWarning ? (
            <div
              className="flex items-start gap-2 text-xs p-2.5 rounded border"
              style={{borderColor: 'var(--wn-warn)'}}
            >
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" style={{color: 'var(--wn-warn)'}} />
              <span>{duplicateWarning}</span>
            </div>
          ) : null}

          <div className="text-xs wn-muted wn-tabular">
            Текущий привязанный адрес: <strong style={{color: 'var(--wn-text)'}}>{activeMac}</strong>
          </div>
        </div>

        {/* Active sequential capture prompt */}
        <div className="wn-sub p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-[11px] uppercase tracking-wider wn-muted">
                Ожидается сигнал ({signalCursor + 1} из {RAW_SIGNALS.length})
              </div>
              <div className="text-base font-semibold mt-0.5">
                {currentSignal.label}
                <span className="ml-2 text-xs wn-muted wn-tabular">{currentSignal.rawCode}</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className="wn-btn wn-btn-primary"
                onClick={() => handleCaptureSignal(slot, currentSignal.id)}
              >
                <Check className="w-4 h-4" />
                Записать «{currentSignal.shortLabel}»
              </button>
              <button
                type="button"
                className="wn-btn"
                onClick={() => setSignalCursor((c) => (c + 1) % RAW_SIGNALS.length)}
              >
                <SkipForward className="w-4 h-4" />
                Пропустить
              </button>
              <button
                type="button"
                className="wn-btn"
                onClick={() => {
                  onClearSlotCalibrations(slot);
                  setSignalCursor(0);
                }}
              >
                <RotateCcw className="w-4 h-4" />
                Перезаписать
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 pt-1">
            {RAW_SIGNALS.map((sig, idx) => {
              const done = captured.has(sig.id);
              const isCurrent = idx === signalCursor;
              return (
                <button
                  key={sig.id}
                  type="button"
                  onClick={() => {
                    setSignalCursor(idx);
                    onRecordCalibration(slot, activeMac, sig.id);
                  }}
                  className={`wn-btn justify-between text-xs py-2 px-2.5 ${isCurrent ? 'wn-btn-primary' : ''}`}
                >
                  <span className="truncate">{sig.shortLabel}</span>
                  {done ? <Check className="w-3.5 h-3.5 shrink-0" /> : null}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            className="wn-btn"
            disabled={isFirst}
            onClick={() => {
              setStep(1);
              setSignalCursor(0);
            }}
          >
            Назад
          </button>
          <button
            type="button"
            className="wn-btn wn-btn-primary"
            onClick={() => {
              setStep(isFirst ? 2 : 3);
              setSignalCursor(0);
            }}
          >
            {isFirst ? 'Далее: кольцо №2' : 'Далее: матрица кнопок'}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-[var(--wn-gap)]">
      <section className="wn-panel space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Мастер калибровки двух колец → один геймпад
            </h2>
            {showHints ? (
              <p className="text-xs wn-muted mt-0.5">
                Разделение сигналов происходит по паре (MAC, сырой жест), поэтому одинаковый свайп
                или клик с разных рук всегда даёт разные кнопки.
              </p>
            ) : null}
          </div>
          <div className="flex items-center gap-1.5">
            {(
              [
                [1, '1. Кольцо №1'],
                [2, '2. Кольцо №2'],
                [3, '3. Привязки'],
              ] as const
            ).map(([num, label]) => (
              <button
                key={num}
                type="button"
                className={`wn-btn text-xs py-1.5 px-3 ${step === num ? 'wn-btn-primary' : ''}`}
                onClick={() => {
                  setStep(num);
                  setSignalCursor(0);
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {step === 1 ? renderRingStep('ring1') : null}
        {step === 2 ? renderRingStep('ring2') : null}

        {step === 3 ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs wn-muted">
                Один и тот же сигнал слева и справа назначается независимо:
                <span className="ml-1.5 wn-tabular">
                  {ring1Mac} ≠ {ring2Mac}
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="wn-btn text-xs" onClick={onResetDefaultBindings}>
                  <RotateCcw className="w-3.5 h-3.5" />
                  Сбросить к стандарту
                </button>
                <button
                  type="button"
                  className="wn-btn wn-btn-primary text-xs"
                  onClick={() => onNavigateTab('gamepad')}
                >
                  Открыть тестер геймпада
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse min-w-[680px]">
                <thead>
                  <tr className="border-b wn-divider text-left">
                    <th className="py-2.5 pr-3 font-semibold">Сырой сигнал</th>
                    <th className="py-2.5 px-3 font-semibold">
                      Кольцо №1 <span className="wn-muted wn-tabular font-normal">({ring1Mac})</span>
                    </th>
                    <th className="py-2.5 px-3 font-semibold">
                      Кольцо №2 <span className="wn-muted wn-tabular font-normal">({ring2Mac})</span>
                    </th>
                    <th className="py-2.5 pl-3 font-semibold">Проверка разделения</th>
                  </tr>
                </thead>
                <tbody className="divide-y wn-divider">
                  {RAW_SIGNALS.map((sig) => {
                    const b1 = getBinding(ring1Mac, sig.id);
                    const b2 = getBinding(ring2Mac, sig.id);
                    const isDistinct = b1 && b2 && b1.control !== b2.control;
                    return (
                      <tr key={sig.id}>
                        <td className="py-2 pr-3">
                          <div className="font-medium">{sig.shortLabel}</div>
                          <div className="wn-muted wn-tabular text-[11px]">{RAW_SIGNAL_MAP[sig.id].rawCode}</div>
                        </td>
                        <td className="py-2 px-3">
                          <div className="flex items-center gap-1.5">
                            <select
                              className="wn-input py-1 px-2 text-xs flex-1"
                              value={b1?.control ?? ''}
                              aria-label={`Кольцо 1 ${sig.label}`}
                              onChange={(e) => {
                                const val = e.target.value as GamepadControlId | '';
                                if (!val) onRemoveGamepadBinding(ring1Mac, sig.id);
                                else onUpdateGamepadBinding(ring1Mac, sig.id, val);
                              }}
                            >
                              <option value="">Не назначено</option>
                              {GAMEPAD_CONTROLS.map((ctrl) => (
                                <option key={ctrl.id} value={ctrl.id}>
                                  {ctrl.label}
                                </option>
                              ))}
                            </select>
                            {b1 ? (
                              <button
                                type="button"
                                className="wn-btn-ghost p-1 rounded cursor-pointer"
                                aria-label="Убрать привязку кольца 1"
                                onClick={() => onRemoveGamepadBinding(ring1Mac, sig.id)}
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            ) : null}
                          </div>
                        </td>
                        <td className="py-2 px-3">
                          <div className="flex items-center gap-1.5">
                            <select
                              className="wn-input py-1 px-2 text-xs flex-1"
                              value={b2?.control ?? ''}
                              aria-label={`Кольцо 2 ${sig.label}`}
                              onChange={(e) => {
                                const val = e.target.value as GamepadControlId | '';
                                if (!val) onRemoveGamepadBinding(ring2Mac, sig.id);
                                else onUpdateGamepadBinding(ring2Mac, sig.id, val);
                              }}
                            >
                              <option value="">Не назначено</option>
                              {GAMEPAD_CONTROLS.map((ctrl) => (
                                <option key={ctrl.id} value={ctrl.id}>
                                  {ctrl.label}
                                </option>
                              ))}
                            </select>
                            {b2 ? (
                              <button
                                type="button"
                                className="wn-btn-ghost p-1 rounded cursor-pointer"
                                aria-label="Убрать привязку кольца 2"
                                onClick={() => onRemoveGamepadBinding(ring2Mac, sig.id)}
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            ) : null}
                          </div>
                        </td>
                        <td className="py-2 pl-3 wn-tabular text-[11px]">
                          {isDistinct ? (
                            <span style={{color: 'var(--wn-ok)'}}>Разные кнопки ✓</span>
                          ) : b1 && b2 ? (
                            <span style={{color: 'var(--wn-warn)'}}>Совпадают</span>
                          ) : (
                            <span className="wn-muted">Частично</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}
      </section>
    </div>
  );
}
