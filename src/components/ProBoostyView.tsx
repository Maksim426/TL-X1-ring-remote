import React, {useEffect, useState} from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  KeyRound,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type {EntitlementSnapshot, ValidationMode} from '../types/app.ts';
import {BOOSTY_URL, PRO_PRICE_RUB} from '../lib/defaults.ts';
import {OFFLINE_WARNING_TEXT, formatOfflineSampleCode} from '../lib/entitlement.ts';

interface ProBoostyViewProps {
  snapshot: EntitlementSnapshot;
  mode: ValidationMode;
  deviceId: string;
  serverHealthy: boolean;
  allowDevCodes: boolean;
  lockoutUntil: number;
  busy: boolean;
  onChangeMode: (mode: ValidationMode) => void;
  onActivateCode: (code: string) => void;
  onDeactivate: () => void;
  onRefreshStatus: () => void;
  onSwitchSimulatedDevice: () => void;
  onIssueDevCode: () => Promise<string | null>;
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
  serverHealthy,
  allowDevCodes,
  lockoutUntil,
  busy,
  onChangeMode,
  onActivateCode,
  onDeactivate,
  onRefreshStatus,
  onSwitchSimulatedDevice,
  onIssueDevCode,
}: ProBoostyViewProps) {
  const [codeInput, setCodeInput] = useState('');
  const [nowTick, setNowTick] = useState(Date.now());
  const [issuing, setIssuing] = useState(false);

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

  return (
    <div className="space-y-[var(--wn-gap)]">
      {/* Main Activation Panel */}
      <section className="wn-panel space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1 max-w-2xl">
            <h2 className="text-xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Pro / Boosty ({PRO_PRICE_RUB} ₽)
            </h2>
            <p className="text-sm wn-muted leading-relaxed">
              После поддержки проекта WeaveNode Lab на {PRO_PRICE_RUB} ₽ откройте закрытый пост на
              Boosty, скопируйте код доступа и введите его ниже.
            </p>
          </div>
          <a
            href={BOOSTY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="wn-btn wn-btn-primary"
          >
            Перейти на Boosty ({PRO_PRICE_RUB} ₽)
            <ExternalLink className="w-4 h-4" />
          </a>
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

        {/* Code input form */}
        <form onSubmit={handleSubmit} className="space-y-3">
          <label className="text-xs font-semibold flex items-center gap-1.5" htmlFor="pro-code-input">
            <KeyRound className="w-3.5 h-3.5" />
            Код доступа из закрытого поста Boosty ({PRO_PRICE_RUB} ₽)
          </label>
          <div className="flex flex-wrap gap-2">
            <input
              id="pro-code-input"
              type="text"
              value={codeInput}
              onChange={(e) => setCodeInput(e.target.value)}
              placeholder={
                mode === 'server' ? 'WNL1-XXXX-XXXX-XXXXXXXX' : 'WNL0-XXXX-XXXX-CCCC'
              }
              disabled={busy || remainingSec > 0}
              className="wn-input wn-tabular flex-1 min-w-[240px]"
              autoComplete="off"
              spellCheck={false}
            />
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
                {mode === 'offline' ? 'Сформировать тестовый WNL0' : 'Выпустить тест-код (dev)'}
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
          Что входит в Standard и Pro ({PRO_PRICE_RUB} ₽)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse min-w-[560px]">
            <thead>
              <tr className="border-b wn-divider text-left">
                <th className="py-2.5 pr-4 font-semibold">Функция</th>
                <th className="py-2.5 px-4 font-semibold">Standard (0 ₽)</th>
                <th className="py-2.5 pl-4 font-semibold">Pro ({PRO_PRICE_RUB} ₽ · Boosty)</th>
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
