import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {Minimize2} from 'lucide-react';
import type {
  AppProfile,
  EntitlementSnapshot,
  EventLogEntry,
  GamepadControlId,
  PersistedAppState,
  RawSignalId,
  RingSlotId,
  TabId,
  ThemePresetId,
  ThemeSettings,
  ToastMessage,
  ValidationMode,
} from './types/app.ts';
import {
  DEFAULT_THEME,
  RAW_SIGNAL_MAP,
  TAB_LABELS,
  THEME_PRESETS,
  createDefaultGamepadBindings,
  createDefaultProfiles,
  generateDeviceId,
  normalizeMac,
} from './lib/defaults.ts';
import {
  applyThemeToDocument,
  loadPersistedState,
  savePersistedState,
} from './lib/storage.ts';
import {EntitlementService} from './lib/entitlement.ts';
import {
  buildExportJson,
  downloadTextFile,
  exportProfilesToToml,
  parseImportJson,
  rebindRingMac,
  resolveGamepadTargets,
  type GamepadActiveMap,
} from './lib/gamepadEngine.ts';
import {ErrorBoundary} from './components/ErrorBoundary.tsx';
import {ToastHost} from './components/ToastHost.tsx';
import {OverviewView} from './components/OverviewView.tsx';
import {CalibrationWizard} from './components/CalibrationWizard.tsx';
import {GamepadTester} from './components/GamepadTester.tsx';
import {ThemeCustomizer} from './components/ThemeCustomizer.tsx';
import {ProBoostyView} from './components/ProBoostyView.tsx';

function makeId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function swapOrder<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const next = [...items];
  const target = index + direction;
  if (target < 0 || target >= next.length) return next;
  const tmp = next[index];
  next[index] = next[target];
  next[target] = tmp;
  return next;
}

function WeaveNodeApp() {
  const initialLoadRef = useRef<{state: PersistedAppState; warning: string | null} | null>(null);
  if (!initialLoadRef.current) {
    initialLoadRef.current = loadPersistedState();
  }

  const [appState, setAppState] = useState<PersistedAppState>(initialLoadRef.current.state);
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [eventLog, setEventLog] = useState<EventLogEntry[]>([]);
  const [serverHealthy, setServerHealthy] = useState(false);
  const [allowDevCodes, setAllowDevCodes] = useState(false);
  const [entitlementBusy, setEntitlementBusy] = useState(false);
  const [entitlement, setEntitlement] = useState<EntitlementSnapshot>({
    state: 'free',
    mode: initialLoadRef.current.state.validationMode,
    deviceId: initialLoadRef.current.state.deviceId,
    message: 'Базовая версия Standard.',
  });

  // Reference-counted virtual gamepad active state keyed by control -> sourceKey.
  const activeRefsRef = useRef<
    Map<GamepadControlId, Map<string, {slot: RingSlotId; mac: string; rawSignal: RawSignalId}>>
  >(new Map());
  const lastSignalTsRef = useRef<Map<string, number>>(new Map());
  const [activeMap, setActiveMap] = useState<GamepadActiveMap>({});
  const inFlightEntitlementRef = useRef(false);
  const bootWarningShownRef = useRef(false);

  const isPro = entitlement.state === 'pro_active';

  const activeProfile = useMemo(() => {
    const found = appState.profiles.find((p) => p.id === appState.activeProfileId);
    return found ?? appState.profiles[0] ?? createDefaultProfiles()[0];
  }, [appState.profiles, appState.activeProfileId]);

  const notify = useCallback(
    (kind: ToastMessage['kind'], title: string, detail?: string) => {
      const id = makeId('toast');
      setToasts((prev) => [...prev.slice(-3), {id, kind, title, detail}]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    },
    [],
  );

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushLog = useCallback(
    (source: EventLogEntry['source'], message: string, detail?: string) => {
      setEventLog((prev) => [
        {id: makeId('ev'), ts: Date.now(), source, message, detail},
        ...prev.slice(0, 59),
      ]);
    },
    [],
  );

  const syncActiveMapFromRefs = useCallback(() => {
    const next: GamepadActiveMap = {};
    for (const [ctrl, sourcesMap] of activeRefsRef.current.entries()) {
      if (sourcesMap.size > 0) {
        next[ctrl] = {
          active: true,
          sources: Array.from(sourcesMap.values()),
        };
      }
    }
    setActiveMap(next);
  }, []);

  const releaseAllForSlot = useCallback(
    (slot: RingSlotId) => {
      let changed = false;
      for (const [ctrl, sourcesMap] of activeRefsRef.current.entries()) {
        for (const [key, val] of sourcesMap.entries()) {
          if (val.slot === slot) {
            sourcesMap.delete(key);
            changed = true;
          }
        }
        if (sourcesMap.size === 0) activeRefsRef.current.delete(ctrl);
      }
      if (changed) syncActiveMapFromRefs();
    },
    [syncActiveMapFromRefs],
  );

  const handleReleaseAll = useCallback(() => {
    activeRefsRef.current.clear();
    syncActiveMapFromRefs();
  }, [syncActiveMapFromRefs]);

  // Apply theme CSS variables whenever theme changes.
  useEffect(() => {
    applyThemeToDocument(appState.theme);
  }, [appState.theme]);

  // Show boot warning once if persisted local JSON was corrupted and recovered.
  useEffect(() => {
    if (!bootWarningShownRef.current && initialLoadRef.current?.warning) {
      bootWarningShownRef.current = true;
      notify('warning', 'Восстановление настроек', initialLoadRef.current.warning);
    }
  }, [notify]);

  // Debounced persistence to localStorage.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const res = savePersistedState(appState);
      if (!res.ok) {
        notify('error', 'Ошибка сохранения', res.error);
      }
    }, 180);
    return () => window.clearTimeout(timer);
  }, [appState, notify]);

  // Check server health & entitlement status on mount / mode / deviceId change.
  const refreshEntitlement = useCallback(
    async (
      modeOverride?: ValidationMode,
      deviceIdOverride?: string,
      stateOverride?: PersistedAppState,
    ) => {
      if (inFlightEntitlementRef.current) return;
      inFlightEntitlementRef.current = true;
      setEntitlementBusy(true);
      const src = stateOverride ?? appState;
      const mode = modeOverride ?? src.validationMode;
      const deviceId = deviceIdOverride ?? src.deviceId;
      try {
        const health = await EntitlementService.checkServerHealth();
        setServerHealthy(health.ok);
        setAllowDevCodes(health.allowDevCodes);

        const snap = await EntitlementService.checkStatus({
          mode,
          deviceId,
          offlineBindings: src.offlineBindings,
          offlineActiveCode: src.offlineActiveCode,
          rateLimit: src.rateLimit,
        });
        setEntitlement(snap);
      } finally {
        inFlightEntitlementRef.current = false;
        setEntitlementBusy(false);
      }
    },
    [appState],
  );

  useEffect(() => {
    void refreshEntitlement();
    // Only run on boot and when validation mode or active deviceId changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appState.validationMode, appState.deviceId]);

  // Enforce safe fallback profile when Pro is not active.
  useEffect(() => {
    if (!isPro && appState.profiles.length > 0 && appState.activeProfileId !== appState.profiles[0].id) {
      setAppState((prev) => ({...prev, activeProfileId: prev.profiles[0].id}));
    }
  }, [isPro, appState.profiles, appState.activeProfileId]);

  // Release stuck buttons whenever Ring 2 disconnects.
  useEffect(() => {
    if (!appState.rings.ring1.connected) releaseAllForSlot('ring1');
    if (!appState.rings.ring2.connected) releaseAllForSlot('ring2');
  }, [appState.rings.ring1.connected, appState.rings.ring2.connected, releaseAllForSlot]);

  // Unified dual-ring signal press with anti-chatter debounce and MAC routing.
  const handlePressSignal = useCallback(
    (slot: RingSlotId, rawSignal: RawSignalId, via?: string) => {
      const ring = appState.rings[slot];
      if (!ring.connected) return;
      const mac = normalizeMac(ring.mac);
      const debounceKey = `${mac}::${rawSignal}`;
      const now = Date.now();
      const prevTs = lastSignalTsRef.current.get(debounceKey) ?? 0;
      if (activeProfile.debounceMs > 0 && now - prevTs < activeProfile.debounceMs) {
        return;
      }
      lastSignalTsRef.current.set(debounceKey, now);

      const targets = resolveGamepadTargets(
        activeProfile.gamepadBindings,
        mac,
        rawSignal,
        isPro && activeProfile.singleRingFallback,
        appState.rings.ring2.connected,
        appState.rings.ring1.mac,
      );

      if (targets.length === 0) {
        pushLog(slot, `${RAW_SIGNAL_MAP[rawSignal].shortLabel} (без привязки)`, mac);
        return;
      }

      const sourceKey = `${slot}:${mac}:${rawSignal}`;
      for (const ctrl of targets) {
        let map = activeRefsRef.current.get(ctrl);
        if (!map) {
          map = new Map();
          activeRefsRef.current.set(ctrl, map);
        }
        map.set(sourceKey, {slot, mac, rawSignal});
      }
      syncActiveMapFromRefs();
      pushLog(
        'gamepad',
        `${slot === 'ring1' ? 'Кольцо №1' : 'Кольцо №2'} · ${RAW_SIGNAL_MAP[rawSignal].shortLabel} → ${targets.join(', ').toUpperCase()}`,
        `${mac}${via ? ` · ${via}` : ''}`,
      );
    },
    [appState.rings, activeProfile, isPro, pushLog, syncActiveMapFromRefs],
  );

  const handleReleaseSignal = useCallback(
    (slot: RingSlotId, rawSignal: RawSignalId) => {
      const mac = normalizeMac(appState.rings[slot].mac);
      const sourceKey = `${slot}:${mac}:${rawSignal}`;
      let changed = false;
      for (const [ctrl, map] of activeRefsRef.current.entries()) {
        if (map.delete(sourceKey)) changed = true;
        if (map.size === 0) activeRefsRef.current.delete(ctrl);
      }
      if (changed) syncActiveMapFromRefs();
    },
    [appState.rings, syncActiveMapFromRefs],
  );

  const handleSimultaneousProofTest = useCallback(() => {
    if (!appState.rings.ring1.connected || !appState.rings.ring2.connected) {
      notify(
        'warning',
        'Подключите оба кольца',
        'Для теста одинакового жеста на разных MAC оба кольца должны быть в сети.',
      );
      return;
    }
    handlePressSignal('ring1', 'btn_up', 'proof');
    handlePressSignal('ring2', 'btn_up', 'proof');
    notify(
      'success',
      'Одинаковый жест «btn_up» разведён по MAC',
      'Проверьте подсветку разных кнопок геймпада (R1 и R2 активны одновременно).',
    );
    window.setTimeout(() => {
      handleReleaseSignal('ring1', 'btn_up');
      handleReleaseSignal('ring2', 'btn_up');
    }, 1100);
  }, [appState.rings, handlePressSignal, handleReleaseSignal, notify]);

  const handleTriggerSignalPulse = useCallback(
    (slot: RingSlotId, rawSignal: RawSignalId, label: string) => {
      const ring = appState.rings[slot];
      const mac = normalizeMac(ring.mac);
      const debounceKey = `pad::${mac}::${rawSignal}`;
      const now = Date.now();
      const prevTs = lastSignalTsRef.current.get(debounceKey) ?? 0;
      if (activeProfile.debounceMs > 0 && now - prevTs < activeProfile.debounceMs) {
        return;
      }
      lastSignalTsRef.current.set(debounceKey, now);
      pushLog(slot, label, mac);
      notify('info', 'Сигнал принят', label);
    },
    [appState.rings, activeProfile.debounceMs, pushLog, notify],
  );

  // Theme handlers
  const handleSelectPreset = useCallback(
    (presetId: ThemePresetId) => {
      const preset = THEME_PRESETS[presetId];
      if (!preset) return;
      setAppState((prev) => ({
        ...prev,
        theme: {
          ...prev.theme,
          presetId: preset.id,
          accentColor: preset.accent,
          radius: preset.defaultRadius,
          density: preset.defaultDensity,
        },
      }));
      notify('info', `Тема: ${preset.name}`);
    },
    [notify],
  );

  const handleUpdateTheme = useCallback((patch: Partial<ThemeSettings>) => {
    setAppState((prev) => ({
      ...prev,
      theme: {...prev.theme, ...patch},
    }));
  }, []);

  const handleMoveTab = useCallback((index: number, direction: -1 | 1) => {
    setAppState((prev) => ({
      ...prev,
      theme: {...prev.theme, tabOrder: swapOrder(prev.theme.tabOrder, index, direction)},
    }));
  }, []);

  const handleMoveCard = useCallback((index: number, direction: -1 | 1) => {
    setAppState((prev) => ({
      ...prev,
      theme: {...prev.theme, cardOrder: swapOrder(prev.theme.cardOrder, index, direction)},
    }));
  }, []);

  const handleResetTheme = useCallback(() => {
    setAppState((prev) => ({
      ...prev,
      theme: {
        ...DEFAULT_THEME,
        tabOrder: [...DEFAULT_THEME.tabOrder],
        cardOrder: [...DEFAULT_THEME.cardOrder],
      },
    }));
    notify('success', 'Оформление сброшено к Monochrome');
  }, [notify]);

  // Profile handlers
  const handleUpdateProfile = useCallback(
    (patch: Partial<AppProfile>) => {
      setAppState((prev) => ({
        ...prev,
        profiles: prev.profiles.map((p) =>
          p.id === prev.activeProfileId ? {...p, ...patch} : p,
        ),
      }));
    },
    [],
  );

  const handleUpdateSlotAction = useCallback(
    (slot: keyof AppProfile['slotActions'], mode: 'tap' | 'hold', action: string) => {
      setAppState((prev) => ({
        ...prev,
        profiles: prev.profiles.map((p) =>
          p.id === prev.activeProfileId
            ? {
                ...p,
                slotActions: {
                  ...p.slotActions,
                  [slot]: {...p.slotActions[slot], [mode]: action},
                },
              }
            : p,
        ),
      }));
    },
    [],
  );

  const handleCreateProfile = useCallback(() => {
    if (!isPro) return;
    const id = makeId('profile');
    const nextNum = appState.profiles.length + 1;
    const newProfile: AppProfile = {
      ...activeProfile,
      id,
      name: `Профиль #${nextNum}`,
      description: 'Пользовательская раскладка Pro',
      gamepadBindings: activeProfile.gamepadBindings.map((b) => ({...b, id: makeId('gb')})),
    };
    setAppState((prev) => ({
      ...prev,
      profiles: [...prev.profiles, newProfile],
      activeProfileId: id,
    }));
    notify('success', `Создан «${newProfile.name}»`);
  }, [isPro, appState.profiles.length, activeProfile, notify]);

  const handleDuplicateProfile = useCallback(() => {
    if (!isPro) return;
    const id = makeId('profile');
    const copy: AppProfile = {
      ...activeProfile,
      id,
      name: `${activeProfile.name} (копия)`.slice(0, 48),
      gamepadBindings: activeProfile.gamepadBindings.map((b) => ({...b, id: makeId('gb')})),
    };
    setAppState((prev) => ({
      ...prev,
      profiles: [...prev.profiles, copy],
      activeProfileId: id,
    }));
    notify('success', 'Профиль продублирован', copy.name);
  }, [isPro, activeProfile, notify]);

  const handleDeleteProfile = useCallback(
    (id: string) => {
      if (!isPro || appState.profiles.length <= 1) return;
      setAppState((prev) => {
        const remaining = prev.profiles.filter((p) => p.id !== id);
        if (remaining.length === 0) return prev;
        return {
          ...prev,
          profiles: remaining,
          activeProfileId:
            prev.activeProfileId === id ? remaining[0].id : prev.activeProfileId,
        };
      });
      notify('info', 'Профиль удалён');
    },
    [isPro, appState.profiles.length, notify],
  );

  // Device & MAC handlers
  const handleToggleRingConnection = useCallback(
    (slot: RingSlotId) => {
      setAppState((prev) => {
        const nextConnected = !prev.rings[slot].connected;
        pushLog(
          slot,
          nextConnected ? 'Кольцо подключено' : 'Кольцо отключено',
          prev.rings[slot].mac,
        );
        return {
          ...prev,
          rings: {
            ...prev.rings,
            [slot]: {
              ...prev.rings[slot],
              connected: nextConnected,
              lastSeenAt: Date.now(),
            },
          },
        };
      });
    },
    [pushLog],
  );

  const handleSimulateMacMismatch = useCallback(
    (slot: RingSlotId) => {
      const rnd = Math.floor(10 + Math.random() * 88).toString(16).toUpperCase();
      const tail = Math.floor(10 + Math.random() * 88).toString(16).toUpperCase();
      const simulated = `B8:D6:1A:${rnd}:9F:${tail}`;
      setAppState((prev) => ({
        ...prev,
        rings: {
          ...prev.rings,
          [slot]: {...prev.rings[slot], mismatchMac: simulated},
        },
      }));
      pushLog('system', `Обнаружена смена MAC у ${slot === 'ring1' ? 'кольца №1' : 'кольца №2'}`, simulated);
      notify(
        'warning',
        'Изменился MAC при переподключении',
        `Получен ${simulated}. Доступна перепривязка в 1 клик.`,
      );
    },
    [pushLog, notify],
  );

  const handleRebindRingMac = useCallback(
    (slot: RingSlotId, newMac: string) => {
      setAppState((prev) => {
        const updated = rebindRingMac(
          slot,
          prev.rings[slot].mac,
          newMac,
          prev.rings,
          prev.calibrations,
          prev.profiles,
        );
        return {
          ...prev,
          rings: updated.rings,
          calibrations: updated.calibrations,
          profiles: updated.profiles,
        };
      });
      pushLog('system', `MAC перепривязан (${slot})`, normalizeMac(newMac));
      notify('success', 'MAC-привязка обновлена', `Все бинды перенесены на ${normalizeMac(newMac)}.`);
    },
    [pushLog, notify],
  );

  const handleDismissMismatch = useCallback((slot: RingSlotId) => {
    setAppState((prev) => ({
      ...prev,
      rings: {
        ...prev.rings,
        [slot]: {...prev.rings[slot], mismatchMac: null},
      },
    }));
  }, []);

  // Calibration handlers
  const handleRecordCalibration = useCallback(
    (slot: RingSlotId, mac: string, rawSignal: RawSignalId) => {
      const cleanMac = normalizeMac(mac);
      setAppState((prev) => {
        const filtered = prev.calibrations.filter(
          (c) => !(c.slot === slot && c.rawSignal === rawSignal),
        );
        return {
          ...prev,
          calibrations: [
            ...filtered,
            {slot, mac: cleanMac, rawSignal, recordedAt: Date.now()},
          ],
        };
      });
      pushLog(slot, `Записан сигнал ${RAW_SIGNAL_MAP[rawSignal].shortLabel}`, cleanMac);
    },
    [pushLog],
  );

  const handleClearSlotCalibrations = useCallback(
    (slot: RingSlotId) => {
      setAppState((prev) => ({
        ...prev,
        calibrations: prev.calibrations.filter((c) => c.slot !== slot),
      }));
      notify('info', `Калибровка ${slot === 'ring1' ? 'кольца №1' : 'кольца №2'} сброшена`);
    },
    [notify],
  );

  const handleUpdateGamepadBinding = useCallback(
    (mac: string, rawSignal: RawSignalId, control: GamepadControlId) => {
      const cleanMac = normalizeMac(mac);
      setAppState((prev) => ({
        ...prev,
        profiles: prev.profiles.map((p) => {
          if (p.id !== prev.activeProfileId) return p;
          const idx = p.gamepadBindings.findIndex(
            (b) => normalizeMac(b.mac) === cleanMac && b.rawSignal === rawSignal,
          );
          if (idx >= 0) {
            const next = [...p.gamepadBindings];
            next[idx] = {...next[idx], control};
            return {...p, gamepadBindings: next};
          }
          return {
            ...p,
            gamepadBindings: [
              ...p.gamepadBindings,
              {id: makeId('gb'), mac: cleanMac, rawSignal, control, delayMs: 0},
            ],
          };
        }),
      }));
    },
    [],
  );

  const handleRemoveGamepadBinding = useCallback((mac: string, rawSignal: RawSignalId) => {
    const cleanMac = normalizeMac(mac);
    setAppState((prev) => ({
      ...prev,
      profiles: prev.profiles.map((p) =>
        p.id === prev.activeProfileId
          ? {
              ...p,
              gamepadBindings: p.gamepadBindings.filter(
                (b) => !(normalizeMac(b.mac) === cleanMac && b.rawSignal === rawSignal),
              ),
            }
          : p,
      ),
    }));
  }, []);

  const handleResetDefaultBindings = useCallback(() => {
    setAppState((prev) => ({
      ...prev,
      profiles: prev.profiles.map((p) =>
        p.id === prev.activeProfileId
          ? {
              ...p,
              gamepadBindings: createDefaultGamepadBindings(
                prev.rings.ring1.mac,
                prev.rings.ring2.mac,
              ),
            }
          : p,
      ),
    }));
    notify('success', 'Привязки геймпада возвращены к стандарту');
  }, [notify]);

  // Export / Import
  const handleExportJson = useCallback(() => {
    const content = buildExportJson({
      kind: 'full',
      theme: appState.theme,
      profiles: appState.profiles,
      activeProfileId: appState.activeProfileId,
      calibrations: appState.calibrations,
    });
    downloadTextFile('weavenode-config.json', content, 'application/json');
    notify('success', 'Конфигурация экспортирована в JSON');
  }, [appState, notify]);

  const handleExportTheme = useCallback(() => {
    const content = buildExportJson({kind: 'theme', theme: appState.theme});
    downloadTextFile('weavenode-theme.json', content, 'application/json');
    notify('success', 'Тема экспортирована в JSON');
  }, [appState.theme, notify]);

  const handleExportToml = useCallback(() => {
    const content = exportProfilesToToml(appState.profiles, appState.activeProfileId);
    downloadTextFile('config.toml', content, 'application/toml');
    notify('success', 'Экспортирован config.toml для TL-X1');
  }, [appState.profiles, appState.activeProfileId, notify]);

  const handleImportJsonText = useCallback(
    (raw: string) => {
      const parsed = parseImportJson(raw);
      if (!parsed.ok) {
        notify('error', 'Ошибка импорта JSON', parsed.error);
        return;
      }
      setAppState((prev) => ({
        ...prev,
        theme: parsed.bundle.theme ?? prev.theme,
        profiles: parsed.bundle.profiles ?? prev.profiles,
        activeProfileId: parsed.bundle.activeProfileId ?? prev.activeProfileId,
        calibrations: parsed.bundle.calibrations ?? prev.calibrations,
      }));
      notify('success', 'Конфигурация успешно импортирована');
    },
    [notify],
  );

  // Entitlement actions
  const handleActivateCode = useCallback(
    async (rawCode: string) => {
      if (inFlightEntitlementRef.current) return;
      inFlightEntitlementRef.current = true;
      setEntitlementBusy(true);
      setEntitlement((prev) => ({
        ...prev,
        state: 'checking',
        message: 'Проверяем код доступа…',
      }));

      try {
        const res = await EntitlementService.activate({
          mode: appState.validationMode,
          rawCode,
          deviceId: appState.deviceId,
          offlineBindings: appState.offlineBindings,
          rateLimit: appState.rateLimit,
        });
        setEntitlement(res.snapshot);
        setAppState((prev) => ({
          ...prev,
          rateLimit: res.nextRateLimit,
          offlineBindings: res.nextOfflineBindings ?? prev.offlineBindings,
          offlineActiveCode: res.nextOfflineActiveCode ?? prev.offlineActiveCode,
        }));
        if (res.snapshot.state === 'pro_active') {
          notify('success', 'Pro-доступ активирован', res.snapshot.message);
        } else {
          notify(
            res.snapshot.state === 'bound_elsewhere' ? 'warning' : 'error',
            'Активация не выполнена',
            res.snapshot.message,
          );
        }
      } finally {
        inFlightEntitlementRef.current = false;
        setEntitlementBusy(false);
      }
    },
    [appState.validationMode, appState.deviceId, appState.offlineBindings, appState.rateLimit, notify],
  );

  const handleDeactivate = useCallback(async () => {
    if (inFlightEntitlementRef.current) return;
    inFlightEntitlementRef.current = true;
    setEntitlementBusy(true);
    try {
      const res = await EntitlementService.deactivate({
        mode: appState.validationMode,
        deviceId: appState.deviceId,
        offlineBindings: appState.offlineBindings,
        offlineActiveCode: appState.offlineActiveCode,
      });
      setEntitlement(res.snapshot);
      setAppState((prev) => ({
        ...prev,
        offlineBindings: res.nextOfflineBindings ?? prev.offlineBindings,
        offlineActiveCode: res.clearOfflineActive ? undefined : prev.offlineActiveCode,
      }));
      notify('info', 'Привязка Pro снята');
    } finally {
      inFlightEntitlementRef.current = false;
      setEntitlementBusy(false);
    }
  }, [appState.validationMode, appState.deviceId, appState.offlineBindings, appState.offlineActiveCode, notify]);

  const handleChangeValidationMode = useCallback(
    (mode: ValidationMode) => {
      setAppState((prev) => ({...prev, validationMode: mode}));
      notify(
        'info',
        mode === 'server' ? 'Режим: серверная проверка' : 'Режим: локальный офлайн-фолбэк',
      );
    },
    [notify],
  );

  const handleSwitchSimulatedDevice = useCallback(() => {
    const nextId = generateDeviceId();
    setAppState((prev) => ({...prev, deviceId: nextId}));
    notify(
      'info',
      'Сгенерирован новый device_id',
      `${nextId}. Попробуйте ввести уже привязанный код для проверки защиты.`,
    );
  }, [notify]);

  const handleIssueDevCode = useCallback(async (): Promise<string | null> => {
    const res = await EntitlementService.issueDevServerCode();
    if ('error' in res) {
      notify('error', 'Не удалось выпустить тест-код', res.error);
      return null;
    }
    notify('success', 'Выпущен тестовый серверный код', 'Нажмите «Активировать Pro».');
    return res.code;
  }, [notify]);

  const orderedTabs = appState.theme.tabOrder;

  return (
    <div
      className="min-h-screen flex flex-col"
      style={{backgroundColor: 'var(--wn-bg)', color: 'var(--wn-text)'}}
    >
      {/* Clean 3-zone top bar */}
      <header
        className="sticky top-0 z-30 border-b backdrop-blur-sm"
        style={{
          backgroundColor: 'var(--wn-surface)',
          borderColor: 'var(--wn-border)',
        }}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
          {/* Left: single brand title */}
          <div className="flex items-center gap-2.5 shrink-0 min-w-0">
            <span
              className="w-2.5 h-2.5 rounded-full shrink-0"
              style={{backgroundColor: isPro ? 'var(--wn-ok)' : 'var(--wn-accent)'}}
            />
            <span
              className="text-sm sm:text-base font-bold tracking-tight truncate"
              style={{fontFamily: 'var(--font-display)'}}
            >
              WeaveNode Lab
            </span>
          </div>

          {/* Center: single-line user-ordered tabs */}
          <nav
            aria-label="Основные разделы"
            className="flex items-center gap-1 overflow-x-auto no-scrollbar py-1"
          >
            {orderedTabs.map((tabId) => {
              const active = activeTab === tabId;
              return (
                <button
                  key={tabId}
                  type="button"
                  onClick={() => setActiveTab(tabId)}
                  aria-current={active ? 'page' : undefined}
                  className={`wn-btn text-xs py-1.5 px-3 ${active ? 'wn-btn-primary' : 'wn-btn-ghost'}`}
                >
                  {TAB_LABELS[tabId]}
                </button>
              );
            })}
          </nav>

          {/* Right: single Lite UI toggle */}
          <button
            type="button"
            onClick={() => handleUpdateTheme({liteMode: !appState.theme.liteMode})}
            className={`wn-btn text-xs py-1.5 px-3 ${appState.theme.liteMode ? 'wn-btn-primary' : ''}`}
            aria-pressed={appState.theme.liteMode}
          >
            <Minimize2 className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Lite UI</span>
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-5 sm:py-6">
        {activeTab === 'overview' ? (
          <OverviewView
            isPro={isPro}
            liteMode={appState.theme.liteMode}
            showHints={appState.theme.showHints}
            cardOrder={appState.theme.cardOrder}
            rings={appState.rings}
            profiles={appState.profiles}
            activeProfile={activeProfile}
            eventLog={eventLog}
            onSelectProfile={(id) =>
              setAppState((prev) => ({...prev, activeProfileId: id}))
            }
            onUpdateProfile={handleUpdateProfile}
            onUpdateSlotAction={handleUpdateSlotAction}
            onCreateProfile={handleCreateProfile}
            onDuplicateProfile={handleDuplicateProfile}
            onDeleteProfile={handleDeleteProfile}
            onToggleRingConnection={handleToggleRingConnection}
            onSimulateMacMismatch={handleSimulateMacMismatch}
            onRebindRingMac={handleRebindRingMac}
            onDismissMismatch={handleDismissMismatch}
            onUpdateRingMac={handleRebindRingMac}
            onTriggerSignalPulse={handleTriggerSignalPulse}
            onExportJson={handleExportJson}
            onExportToml={handleExportToml}
            onImportJsonText={handleImportJsonText}
            onNavigateTab={setActiveTab}
            onClearLog={() => setEventLog([])}
          />
        ) : null}

        {activeTab === 'calibration' ? (
          <CalibrationWizard
            isPro={isPro}
            showHints={appState.theme.showHints}
            rings={appState.rings}
            calibrations={appState.calibrations}
            activeProfile={activeProfile}
            onUpdateRingMac={handleRebindRingMac}
            onRecordCalibration={handleRecordCalibration}
            onClearSlotCalibrations={handleClearSlotCalibrations}
            onUpdateGamepadBinding={handleUpdateGamepadBinding}
            onRemoveGamepadBinding={handleRemoveGamepadBinding}
            onResetDefaultBindings={handleResetDefaultBindings}
            onNavigateTab={setActiveTab}
            onNotify={notify}
          />
        ) : null}

        {activeTab === 'gamepad' ? (
          <GamepadTester
            isPro={isPro}
            showHints={appState.theme.showHints}
            rings={appState.rings}
            activeProfile={activeProfile}
            activeMap={activeMap}
            eventLog={eventLog}
            onPressSignal={handlePressSignal}
            onReleaseSignal={handleReleaseSignal}
            onReleaseAll={handleReleaseAll}
            onSimultaneousProofTest={handleSimultaneousProofTest}
            onToggleRing2={() => handleToggleRingConnection('ring2')}
            onSimulateMacMismatchRing2={() => handleSimulateMacMismatch('ring2')}
            onNavigateTab={setActiveTab}
            onClearLog={() => setEventLog([])}
          />
        ) : null}

        {activeTab === 'appearance' ? (
          <ThemeCustomizer
            isPro={isPro}
            theme={appState.theme}
            onSelectPreset={handleSelectPreset}
            onUpdateTheme={handleUpdateTheme}
            onMoveTab={handleMoveTab}
            onMoveCard={handleMoveCard}
            onResetTheme={handleResetTheme}
            onExportTheme={handleExportTheme}
            onImportJsonText={handleImportJsonText}
            onNavigateTab={setActiveTab}
          />
        ) : null}

        {activeTab === 'pro' ? (
          <ProBoostyView
            snapshot={entitlement}
            mode={appState.validationMode}
            deviceId={appState.deviceId}
            serverHealthy={serverHealthy}
            allowDevCodes={allowDevCodes}
            lockoutUntil={appState.rateLimit.lockoutUntil}
            busy={entitlementBusy}
            onChangeMode={handleChangeValidationMode}
            onActivateCode={(code) => void handleActivateCode(code)}
            onDeactivate={() => void handleDeactivate()}
            onRefreshStatus={() => void refreshEntitlement()}
            onSwitchSimulatedDevice={handleSwitchSimulatedDevice}
            onIssueDevCode={handleIssueDevCode}
          />
        ) : null}
      </main>

      <ToastHost toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <WeaveNodeApp />
    </ErrorBoundary>
  );
}
