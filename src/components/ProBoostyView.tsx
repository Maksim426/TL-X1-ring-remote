import React, {useEffect, useState} from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  ClipboardPaste,
  Copy,
  ExternalLink,
  KeyRound,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type {EntitlementSnapshot, ValidationMode} from '../types/app.ts';
import {BOOSTY_URL, PRO_PRICE_RUB} from '../lib/defaults.ts';
import {
  BOOSTY_CLIPBOARD_REMINDER,
  OFFLINE_WARNING_TEXT,
  formatOfflineSampleCode,
  readTextFromClipboard,
} from '../lib/entitlement.ts';

interface ProBoostyViewProps {
  snapshot: EntitlementSnapshot;
  mode: ValidationMode;
  deviceId: string;
  entitlementEndpoint: string;
  lastGeneratedCode?: string;
  serverHealthy: boolean;
  allowDevCodes: boolean;
  lockoutUntil: number;
  busy: boolean;
  onChangeMode: (mode: ValidationMode) => void;
  onChangeEndpoint: (endpoint: string) => void;
  onCopyCodeAndOpenBoosty: () => Promise<void>;
  onCopyText: (text: string, label?: string) => Promise<void>;
  onActivateCode: (code: string) => void;
  onDeactivate: () => void;
  onRefreshStatus: () => void;
  onSwitchSimulatedDevice: () => void;
  onIssueDevCode: () => Promise<string | null>;
  onNotify: (kind: 'info' | 'success' | 'warning' | 'error', title: string, detail?: string) => void;
}

const STATE_LABEL: Record<
  EntitlementSnapshot['state'],
  {text: string; color: string}
> = {
  free: {text: 'Standard (бесплатная версия)', color: 'var(--wn-muted)'},
  checking: {text: 'Проверка кода…', color: 'var(--wn-muted)'},
  pro_active: {text: 'Pro активен', color: 'var(--wn-ok)'},
  invalid: {text: 'Код недействителен', color: 'var(--wn-err)'},
  bound_elsewhere: {text: 'Код уже привязан к другому устройству', color: 'var(--wn-warn)'},
  error: {text: 'Ошибка проверки / ограничение ввода', color: 'var(--wn-err)'},
};

export function ProBoostyView({
  snapshot,
  mode,
  deviceId,
  entitlementEndpoint,
  lastGeneratedCode,
  serverHealthy,
  allowDevCodes,
  lockoutUntil,
  busy,
  onChangeMode,
  onChangeEndpoint,
  onCopyCodeAndOpenBoosty,
  onCopyText,
  onActivateCode,
  onDeactivate,
  onRefreshStatus,
  onSwitchSimulatedDevice,
  onIssueDevCode,
  onNotify,
}: ProBoostyViewProps) {
  const [codeInput, setCodeInput] = useState('');
  const [nowTick, setNowTick] = useState(Date.now());
  const [issuing, setIssuing] = useState(false);
  const [copiedBanner, setCopiedBanner] = useState(false);
  const [openingBoosty, setOpeningBoosty] = useState(false);
  const [endpointDraft, setEndpointDraft] = useState(entitlementEndpoint);

  useEffect(() => {
    setEndpointDraft(entitlementEndpoint);
  }, [entitlementEndpoint]);

  const remainingMs = Math.max(0, lockoutUntil - nowTick);
  const remainingSec = Math.ceil(remainingMs / 1000);

  useEffect(() => {
    if (lockoutUntil <= Date.now()) return;
    const id = window.setInterval(() => setNowTick(Date.now()), 500);
    return () => window.clearInterval(id);
  }, [lockoutUntil]);

  const statusMeta = STATE_LABEL[snapshot.state];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || remainingSec > 0) return;
    onActivateCode(codeInput);
  };

  const handleGenerateTestCode = async () => {
    if (issuing) return;
    setIssuing(true);
    try {
      if (mode === 'offline') {
        setCodeInput(formatOfflineSampleCode());
      } else {
        const code = await onIssueDevCode();
        if (code) setCodeInput(code);
      }
    } finally {
      setIssuing(false);
    }
  };

  const handleOpenProFlow = async () => {
    if (openingBoosty) return;
    setOpeningBoosty(true);
    try {
      await onCopyCodeAndOpenBoosty();
      setCopiedBanner(true);
      window.setTimeout(() => setCopiedBanner(false), 5000);
    } finally {
      setOpeningBoosty(false);
    }
  };

  const handlePasteFromClipboard = async () => {
    const res = await readTextFromClipboard();
    if (!res.ok) {
      onNotify('warning', 'Не удалось прочитать буфер обмена', res.error);
      return;
    }
    const trimmed = res.text.trim();
    if (!trimmed) {
      onNotify('info', 'Буфер обмена пуст', 'Сначала скопируйте код доступа.');
      return;
    }
    setCodeInput(trimmed);
    onNotify('success', 'Код вставлен из буфера обмена');
  };

  const handleSaveEndpoint = () => {
    const cleaned = endpointDraft.trim();
    if (cleaned && !cleaned.startsWith('/') && !/^https?:\/\//i.test(cleaned)) {
      onNotify(
        'error',
        'Неверный адрес endpoint',
        'Укажите относительный путь (/api/...) или полный URL http(s)://...',
      );
      return;
    }
    onChangeEndpoint(cleaned);
    onNotify(
      'success',
      cleaned ? 'Endpoint проверки сохранён' : 'Используется встроенный endpoint',
      cleaned || '/api/entitlement/*',
    );
  };

  return (
    <div className="space-y-[var(--wn-gap)]">
      {/* Main Activation Panel */}
      <section className="wn-panel space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1 max-w-2xl">
            <h2 className="text-xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Pro / Boosty ({PRO_PRICE_RUB} ₽/мес)
            </h2>
            <p className="text-sm wn-muted leading-relaxed">
              Нажмите «Открыть Pro за {PRO_PRICE_RUB} ₽/мес» — код, привязанный к вашему устройству,
              автоматически скопируется в буфер обмена перед переходом на оформление подписки Boosty.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="wn-btn wn-btn-primary"
              onClick={() => void handleOpenProFlow()}
              disabled={openingBoosty}
            >
              {openingBoosty ? 'Подготовка кода…' : `Открыть Pro за ${PRO_PRICE_RUB} ₽/мес`}
              <ExternalLink className="w-4 h-4" />
            </button>
            <a
              href={BOOSTY_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="wn-btn text-xs"
            >
              Подписка Boosty
            </a>
          </div>
        </div>

        {/* Prominent Clipboard Reminder Banner */}
        <div
          className="wn-sub p-4 flex flex-wrap items-start gap-3 border-2"
          style={{borderColor: copiedBanner ? 'var(--wn-ok)' : 'var(--wn-warn)'}}
          role="note"
        >
          {copiedBanner ? (
            <ClipboardCheck className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-ok)'}} />
          ) : (
            <AlertTriangle className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-warn)'}} />
          )}
          <div className="flex-1 min-w-[220px] space-y-1">
            <div className="text-sm font-semibold leading-snug">
              {BOOSTY_CLIPBOARD_REMINDER}
            </div>
            <div className="text-xs wn-muted leading-relaxed">
              {copiedBanner
                ? 'Код скопирован в буфер обмена — вставьте его при оплате или в поле активации ниже.'
                : `При нажатии «Открыть Pro за ${PRO_PRICE_RUB} ₽/мес» генерируется персональный код формата WN-XXXX, привязанный к вашему device_id.`}
            </div>
            {lastGeneratedCode ? (
              <div className="pt-1.5 flex flex-wrap items-center gap-2">
                <code className="text-xs wn-tabular font-semibold px-2 py-1 rounded border" style={{borderColor: 'var(--wn-border-strong)'}}>
                  {lastGeneratedCode}
                </code>
                <button
                  type="button"
                  className="wn-btn text-xs py-1 px-2.5"
                  onClick={() => void onCopyText(lastGeneratedCode, 'Код скопирован')}
                >
                  <Copy className="w-3.5 h-3.5" />
                  Скопировать код
                </button>
                <button
                  type="button"
                  className="wn-btn text-xs py-1 px-2.5"
                  onClick={() => setCodeInput(lastGeneratedCode)}
                >
                  Подставить в поле ввода
                </button>
              </div>
            ) : null}
          </div>
        </div>

        {/* Step-by-step Pro Activation Guide */}
        <div className="wn-sub p-4 space-y-2.5">
          <div className="text-xs font-semibold uppercase tracking-wider wn-muted">
            Инструкция по получению и активации Pro ({PRO_PRICE_RUB} ₽/мес)
          </div>
          <ol className="space-y-1.5 text-xs leading-relaxed list-decimal list-inside">
            <li>
              Нажмите <strong>«Открыть Pro за {PRO_PRICE_RUB} ₽/мес»</strong> — персональный код скопируется в буфер обмена и откроется подписка Boosty.
            </li>
            <li>
              Оформите ежемесячную подписку ({PRO_PRICE_RUB} ₽/мес) и привяжите ваш Telegram в настройках Boosty.
            </li>
            <li>
              Отправьте команду <code className="wn-tabular font-semibold">/pro</code> в Telegram-боте WeaveNode Lab, чтобы получить или подтвердить код доступа на 1 устройство.
            </li>
            <li>
              Вернитесь сюда, нажмите <strong>«Вставить из буфера»</strong> и затем <strong>«Активировать Pro»</strong>.
            </li>
          </ol>
        </div>

        {/* Status banner */}
        <div
          className="wn-sub p-4 flex flex-wrap items-center justify-between gap-3"
          style={
            snapshot.state === 'pro_active'
              ? {borderColor: 'var(--wn-ok)'}
              : snapshot.state === 'bound_elsewhere'
                ? {borderColor: 'var(--wn-warn)'}
                : snapshot.state === 'invalid' || snapshot.state === 'error'
                  ? {borderColor: 'var(--wn-err)'}
                  : undefined
          }
        >
          <div className="flex items-start gap-3">
            {snapshot.state === 'pro_active' ? (
              <CheckCircle2 className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-ok)'}} />
            ) : snapshot.state === 'bound_elsewhere' ? (
              <AlertTriangle className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-warn)'}} />
            ) : snapshot.state === 'invalid' || snapshot.state === 'error' ? (
              <ShieldAlert className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-err)'}} />
            ) : (
              <ShieldCheck className="w-5 h-5 mt-0.5 shrink-0" style={{color: 'var(--wn-muted)'}} />
            )}
            <div className="space-y-0.5">
              <div className="text-sm font-semibold" style={{color: statusMeta.color}}>
                {statusMeta.text}
              </div>
              <div className="text-xs wn-muted">{snapshot.message}</div>
              {snapshot.maskedCode ? (
                <div className="text-xs wn-tabular wn-muted pt-1">
                  Код: {snapshot.maskedCode} · Активаций: {snapshot.activationCount ?? 1}/
                  {snapshot.maxDevices ?? 1}
                  {snapshot.expiresAt
                    ? ` · До ${new Date(snapshot.expiresAt).toLocaleDateString('ru-RU')}`
                    : ''}
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button type="button" className="wn-btn text-xs py-1.5" onClick={onRefreshStatus} disabled={busy}>
              <RefreshCw className="w-3.5 h-3.5" />
              Обновить статус
            </button>
            {snapshot.state === 'pro_active' ? (
              <button type="button" className="wn-btn text-xs py-1.5" onClick={onDeactivate} disabled={busy}>
                Снять привязку
              </button>
            ) : null}
          </div>
        </div>

        {/* Mode Switcher */}
        <div className="grid md:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => onChangeMode('server')}
            className={`wn-sub p-3.5 text-left space-y-1 cursor-pointer transition-colors ${mode === 'server' ? 'border-2' : ''}`}
            style={mode === 'server' ? {borderColor: 'var(--wn-accent)'} : undefined}
          >
            <div className="flex items-center justify-between gap-2 text-xs font-semibold">
              <span>Серверная проверка (рекомендуется)</span>
              <span
                className="wn-tabular"
                style={{color: serverHealthy ? 'var(--wn-ok)' : 'var(--wn-warn)'}}
              >
                {serverHealthy ? 'API онлайн' : 'Нет связи'}
              </span>
            </div>
            <div className="text-xs wn-muted leading-snug">
              Секрет подписи хранится только на сервере. Проверяется срок, лимит устройств (1
              device_id) и частота попыток ввода.
            </div>
          </button>

          <button
            type="button"
            onClick={() => onChangeMode('offline')}
            className={`wn-sub p-3.5 text-left space-y-1 cursor-pointer transition-colors ${mode === 'offline' ? 'border-2' : ''}`}
            style={mode === 'offline' ? {borderColor: 'var(--wn-accent)'} : undefined}
          >
            <div className="flex items-center justify-between gap-2 text-xs font-semibold">
              <span>Локальный офлайн-фолбэк</span>
              <span className="wn-muted wn-tabular">WNL0-…</span>
            </div>
            <div className="text-xs wn-muted leading-snug">
              Проверяет формат, контрольную сумму и локальную привязку к device_id без интернета.
            </div>
          </button>
        </div>

        {/* Honest warning for client-side fallback */}
        {mode === 'offline' ? (
          <div
            className="wn-sub p-3.5 flex items-start gap-2.5 text-xs"
            style={{borderColor: 'var(--wn-warn)'}}
          >
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" style={{color: 'var(--wn-warn)'}} />
            <span className="leading-relaxed">{OFFLINE_WARNING_TEXT}</span>
          </div>
        ) : null}

        {/* Configurable server endpoint */}
        {mode === 'server' ? (
          <div className="wn-sub p-3.5 space-y-2">
            <label className="text-xs font-semibold block" htmlFor="entitlement-endpoint-input">
              Серверный endpoint проверки (необязательно)
            </label>
            <div className="flex flex-wrap gap-2">
              <input
                id="entitlement-endpoint-input"
                type="url"
                value={endpointDraft}
                onChange={(e) => setEndpointDraft(e.target.value)}
                placeholder="Пусто = встроенный /api/entitlement/*"
                className="wn-input wn-tabular flex-1 min-w-[220px] text-xs py-1.5"
                spellCheck={false}
              />
              <button type="button" className="wn-btn text-xs py-1.5" onClick={handleSaveEndpoint}>
                Применить
              </button>
              {entitlementEndpoint ? (
                <button
                  type="button"
                  className="wn-btn text-xs py-1.5"
                  onClick={() => {
                    setEndpointDraft('');
                    onChangeEndpoint('');
                  }}
                >
                  Сброс
                </button>
              ) : null}
            </div>
            <div className="text-[11px] wn-muted">
              Честная пометка: в серверном режиме код проверяет ваш backend с защитой от перебора и
              привязкой к 1 device_id. Если сервер недоступен, используйте локальный офлайн-фолбэк.
            </div>
          </div>
        ) : null}

        {/* Code input form */}
        <form onSubmit={handleSubmit} className="space-y-3">
          <label className="text-xs font-semibold flex items-center gap-1.5" htmlFor="pro-code-input">
            <KeyRound className="w-3.5 h-3.5" />
            Код доступа из буфера обмена / Boosty ({PRO_PRICE_RUB} ₽/мес)
          </label>
          <div className="flex flex-wrap gap-2">
            <input
              id="pro-code-input"
              type="text"
              value={codeInput}
              onChange={(e) => setCodeInput(e.target.value)}
              placeholder={
                mode === 'server' ? 'WNL1-XXXX-XXXX-XXXXXXXX' : 'WN-XXXX-XXXX-CCCC'
              }
              disabled={busy || remainingSec > 0}
              className="wn-input wn-tabular flex-1 min-w-[220px]"
              autoComplete="off"
              spellCheck={false}
            />
            <button
              type="button"
              className="wn-btn text-xs"
              onClick={() => void handlePasteFromClipboard()}
              disabled={busy || remainingSec > 0}
            >
              <ClipboardPaste className="w-3.5 h-3.5" />
              Вставить из буфера
            </button>
            <button
              type="submit"
              className="wn-btn wn-btn-primary"
              disabled={busy || remainingSec > 0}
            >
              {remainingSec > 0
                ? `Подождите ${remainingSec} с`
                : busy
                  ? 'Проверка…'
                  : 'Активировать Pro'}
            </button>
            {mode === 'offline' || allowDevCodes ? (
              <button
                type="button"
                className="wn-btn text-xs"
                onClick={() => void handleGenerateTestCode()}
                disabled={issuing}
                title="Только для локальной проверки в тестовом окружении"
              >
                <Sparkles className="w-3.5 h-3.5" />
                {mode === 'offline' ? 'Тестовый WNL0' : 'Тест-код (dev)'}
              </button>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs wn-muted">
            <span>
              Текущий <code className="wn-tabular">device_id</code>:{' '}
              <strong className="wn-tabular" style={{color: 'var(--wn-text)'}}>
                {deviceId}
              </strong>
            </span>
            <button
              type="button"
              className="underline underline-offset-4 cursor-pointer"
              onClick={onSwitchSimulatedDevice}
            >
              Сменить device_id (тест привязки к другому ПК)
            </button>
          </div>
        </form>
      </section>

      {/* Standard vs Pro Comparison */}
      <section className="wn-panel space-y-3">
        <h3 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
          Что входит в Standard и Pro ({PRO_PRICE_RUB} ₽/мес)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse min-w-[560px]">
            <thead>
              <tr className="border-b wn-divider text-left">
                <th className="py-2.5 pr-4 font-semibold">Функция</th>
                <th className="py-2.5 px-4 font-semibold">Standard (0 ₽)</th>
                <th className="py-2.5 pl-4 font-semibold">Pro ({PRO_PRICE_RUB} ₽/мес · Boosty)</th>
              </tr>
            </thead>
            <tbody className="divide-y wn-divider">
              {[
                ['Поддержка 1 кольца TL-X1', 'Да (7 кнопок, нажатие + удержание)', 'Да'],
                ['2 кольца как один виртуальный геймпад (по MAC)', '—', 'Да, независимая маршрутизация'],
                ['Мастер калибровки двух колец (3 шага)', '—', 'Да, с защитой от дубликата MAC'],
                ['Профили и быстрое переключение', '1 базовый профиль', 'Несколько, создание, копирование'],
                ['Пороги, антидребезг, мёртвая зона, оси X/Y', 'Базовые значения', 'Полная ручная настройка'],
                ['Фолбэк при отключении кольца №2', '—', 'Да, резервный слой на кольце №1'],
                ['Темы интерфейса и Lite UI', '5 пресетов + Lite UI', 'Все пресеты + ручная кастомизация'],
                ['Порядок вкладок/карточек и JSON экспорт/импорт', 'Экспорт TOML для TL-X1', 'JSON + TOML (темы и профили)'],
              ].map(([feature, std, pro]) => (
                <tr key={feature}>
                  <td className="py-2.5 pr-4 font-medium">{feature}</td>
                  <td className="py-2.5 px-4 wn-muted">{std}</td>
                  <td className="py-2.5 pl-4 font-medium">{pro}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
