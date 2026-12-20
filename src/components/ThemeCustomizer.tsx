import React, {useRef} from 'react';
import {
  ArrowDown,
  ArrowUp,
  Download,
  Lock,
  RotateCcw,
  Upload,
} from 'lucide-react';
import type {
  DensityMode,
  OverviewCardId,
  TabId,
  ThemePresetId,
  ThemeSettings,
} from '../types/app.ts';
import {
  ACCENT_SWATCHES,
  CARD_LABELS,
  PRO_PRICE_RUB,
  TAB_LABELS,
  THEME_PRESETS,
} from '../lib/defaults.ts';

interface ThemeCustomizerProps {
  isPro: boolean;
  theme: ThemeSettings;
  onSelectPreset: (presetId: ThemePresetId) => void;
  onUpdateTheme: (patch: Partial<ThemeSettings>) => void;
  onMoveTab: (index: number, direction: -1 | 1) => void;
  onMoveCard: (index: number, direction: -1 | 1) => void;
  onResetTheme: () => void;
  onExportTheme: () => void;
  onImportJsonText: (raw: string) => void;
  onNavigateTab: (tab: TabId) => void;
}

const PRESET_LIST = Object.values(THEME_PRESETS);

export function ThemeCustomizer({
  isPro,
  theme,
  onSelectPreset,
  onUpdateTheme,
  onMoveTab,
  onMoveCard,
  onResetTheme,
  onExportTheme,
  onImportJsonText,
  onNavigateTab,
}: ThemeCustomizerProps) {
  const fileRef = useRef<HTMLInputElement>(null);

  const handleImport = (e: React.ChangeEvent<HTMLInputElement>) => {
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

  return (
    <div className="space-y-[var(--wn-gap)]">
      {/* Free Presets + Lite UI */}
      <section className="wn-panel space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Пресеты оформления (доступны в Standard и Pro)
            </h2>
            <p className="text-xs wn-muted mt-0.5">
              Переключение тем и упрощённого режима UI работает мгновенно и сохраняется локально.
            </p>
          </div>
          <button type="button" className="wn-btn text-xs" onClick={onResetTheme}>
            <RotateCcw className="w-3.5 h-3.5" />
            Сбросить тему
          </button>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {PRESET_LIST.map((preset) => {
            const active = theme.presetId === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => onSelectPreset(preset.id)}
                className="text-left p-3.5 border transition-colors cursor-pointer space-y-2.5"
                style={{
                  borderRadius: 'var(--wn-radius-sm)',
                  backgroundColor: preset.bg,
                  color: preset.text,
                  borderColor: active ? 'var(--wn-accent)' : preset.borderStrong,
                  borderWidth: active ? '2px' : '1px',
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold">{preset.name}</span>
                  <span
                    className="w-3.5 h-3.5 rounded-full border shrink-0"
                    style={{backgroundColor: preset.accent, borderColor: preset.borderStrong}}
                  />
                </div>
                <div className="flex gap-1">
                  <span
                    className="h-2.5 flex-1 rounded-sm"
                    style={{backgroundColor: preset.surface}}
                  />
                  <span
                    className="h-2.5 flex-1 rounded-sm"
                    style={{backgroundColor: preset.surfaceAlt}}
                  />
                  <span
                    className="h-2.5 flex-1 rounded-sm"
                    style={{backgroundColor: preset.border}}
                  />
                </div>
                <div className="text-[11px]" style={{color: preset.muted}}>
                  {preset.description}
                </div>
              </button>
            );
          })}
        </div>

        <div className="pt-2 border-t wn-divider flex flex-wrap items-center justify-between gap-3">
          <label className="inline-flex items-center gap-2.5 cursor-pointer text-sm">
            <input
              type="checkbox"
              checked={theme.liteMode}
              onChange={(e) => onUpdateTheme({liteMode: e.target.checked})}
              className="accent-[var(--wn-accent)]"
            />
            <span>
              <strong>Упрощённый UI (Lite)</strong> — скрывает вторичные панели, оставляя статус,
              профиль и быстрый тест
            </span>
          </label>
        </div>
      </section>

      {/* Manual Pro Customization */}
      <section className="wn-panel space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            {!isPro ? <Lock className="w-4 h-4 shrink-0" /> : null}
            <h2 className="text-base font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Ручная настройка интерфейса {!isPro ? `(Pro · ${PRO_PRICE_RUB} ₽)` : ''}
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="wn-btn text-xs"
              disabled={!isPro}
              onClick={onExportTheme}
            >
              <Download className="w-3.5 h-3.5" />
              Экспорт JSON
            </button>
            <button
              type="button"
              className="wn-btn text-xs"
              disabled={!isPro}
              onClick={() => fileRef.current?.click()}
            >
              <Upload className="w-3.5 h-3.5" />
              Импорт JSON
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="application/json,.json"
              className="hidden"
              onChange={handleImport}
            />
          </div>
        </div>

        {!isPro ? (
          <div className="wn-sub p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
            <span className="wn-muted">
              Пресеты и Lite UI бесплатны. Тонкая настройка радиусов, плотности, шрифта, порядка
              вкладок и экспорт/импорт JSON открываются в Pro.
            </span>
            <button
              type="button"
              className="wn-btn wn-btn-primary text-xs py-1.5"
              onClick={() => onNavigateTab('pro')}
            >
              Открыть Pro за {PRO_PRICE_RUB} ₽
            </button>
          </div>
        ) : null}

        <div className="grid md:grid-cols-3 gap-4">
          {/* Density */}
          <div className="wn-sub p-3.5 space-y-2.5">
            <div className="text-xs font-semibold">Плотность карточек</div>
            <div className="grid grid-cols-3 gap-1.5">
              {(
                [
                  ['compact', 'Compact'],
                  ['cozy', 'Cozy'],
                  ['spacious', 'Spacious'],
                ] as Array<[DensityMode, string]>
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  disabled={!isPro}
                  className={`wn-btn text-xs py-1.5 px-2 ${theme.density === id ? 'wn-btn-primary' : ''}`}
                  onClick={() => onUpdateTheme({density: id})}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Radius */}
          <label className="wn-sub p-3.5 space-y-2.5 block">
            <div className="flex justify-between text-xs">
              <span className="font-semibold">Скругление углов</span>
              <span className="wn-tabular wn-muted">{theme.radius} px</span>
            </div>
            <input
              type="range"
              min={0}
              max={20}
              step={1}
              disabled={!isPro}
              value={theme.radius}
              onChange={(e) => onUpdateTheme({radius: Number(e.target.value)})}
              className="w-full accent-[var(--wn-accent)]"
            />
          </label>

          {/* Font size */}
          <label className="wn-sub p-3.5 space-y-2.5 block">
            <div className="flex justify-between text-xs">
              <span className="font-semibold">Размер шрифта</span>
              <span className="wn-tabular wn-muted">{theme.fontSize} px</span>
            </div>
            <input
              type="range"
              min={12}
              max={17}
              step={1}
              disabled={!isPro}
              value={theme.fontSize}
              onChange={(e) => onUpdateTheme({fontSize: Number(e.target.value)})}
              className="w-full accent-[var(--wn-accent)]"
            />
          </label>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          {/* Accent swatches */}
          <div className="wn-sub p-3.5 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">Акцентный цвет</span>
              <span className="wn-tabular wn-muted">{theme.accentColor.toUpperCase()}</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {ACCENT_SWATCHES.map((swatch) => (
                <button
                  key={swatch}
                  type="button"
                  disabled={!isPro}
                  aria-label={`Выбрать акцент ${swatch}`}
                  onClick={() => onUpdateTheme({accentColor: swatch})}
                  className="w-7 h-7 rounded-full border cursor-pointer disabled:opacity-40"
                  style={{
                    backgroundColor: swatch,
                    borderColor:
                      theme.accentColor.toLowerCase() === swatch.toLowerCase()
                        ? 'var(--wn-text)'
                        : 'var(--wn-border-strong)',
                    borderWidth:
                      theme.accentColor.toLowerCase() === swatch.toLowerCase() ? '2px' : '1px',
                  }}
                />
              ))}
              <input
                type="color"
                disabled={!isPro}
                value={theme.accentColor}
                aria-label="Свой акцентный цвет"
                onChange={(e) => onUpdateTheme({accentColor: e.target.value})}
                className="w-8 h-7 rounded border cursor-pointer disabled:opacity-40"
                style={{borderColor: 'var(--wn-border-strong)', backgroundColor: 'transparent'}}
              />
            </div>
          </div>

          {/* Toggles */}
          <div className="wn-sub p-3.5 flex flex-wrap items-center gap-x-5 gap-y-2.5 text-xs">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                disabled={!isPro}
                checked={theme.showBorders}
                onChange={(e) => onUpdateTheme({showBorders: e.target.checked})}
                className="accent-[var(--wn-accent)]"
              />
              <span>Показывать рамки</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                disabled={!isPro}
                checked={theme.showHints}
                onChange={(e) => onUpdateTheme({showHints: e.target.checked})}
                className="accent-[var(--wn-accent)]"
              />
              <span>Подсказки в интерфейсе</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                disabled={!isPro}
                checked={theme.animations}
                onChange={(e) => onUpdateTheme({animations: e.target.checked})}
                className="accent-[var(--wn-accent)]"
              />
              <span>Анимации переходов</span>
            </label>
          </div>
        </div>

        {/* Order customization */}
        <div className="grid md:grid-cols-2 gap-4">
          <div className="wn-sub p-3.5 space-y-2.5">
            <div className="text-xs font-semibold">Порядок вкладок навигации</div>
            <div className="space-y-1.5">
              {theme.tabOrder.map((tabId, idx) => (
                <div
                  key={tabId}
                  className="flex items-center justify-between gap-2 text-xs py-1 px-2 border"
                  style={{borderRadius: 'var(--wn-radius-sm)', borderColor: 'var(--wn-border)'}}
                >
                  <span>{TAB_LABELS[tabId]}</span>
                  <div className="flex gap-1">
                    <button
                      type="button"
                      disabled={!isPro || idx === 0}
                      onClick={() => onMoveTab(idx, -1)}
                      aria-label={`Поднять вкладку ${TAB_LABELS[tabId]}`}
                      className="wn-btn-ghost p-1 rounded cursor-pointer disabled:opacity-30"
                    >
                      <ArrowUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={!isPro || idx === theme.tabOrder.length - 1}
                      onClick={() => onMoveTab(idx, 1)}
                      aria-label={`Опустить вкладку ${TAB_LABELS[tabId]}`}
                      className="wn-btn-ghost p-1 rounded cursor-pointer disabled:opacity-30"
                    >
                      <ArrowDown className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="wn-sub p-3.5 space-y-2.5">
            <div className="text-xs font-semibold">Порядок карточек на главном экране</div>
            <div className="space-y-1.5">
              {theme.cardOrder.map((cardId: OverviewCardId, idx) => (
                <div
                  key={cardId}
                  className="flex items-center justify-between gap-2 text-xs py-1 px-2 border"
                  style={{borderRadius: 'var(--wn-radius-sm)', borderColor: 'var(--wn-border)'}}
                >
                  <span className="truncate">{CARD_LABELS[cardId]}</span>
                  <div className="flex gap-1 shrink-0">
                    <button
                      type="button"
                      disabled={!isPro || idx === 0}
                      onClick={() => onMoveCard(idx, -1)}
                      aria-label={`Поднять блок ${CARD_LABELS[cardId]}`}
                      className="wn-btn-ghost p-1 rounded cursor-pointer disabled:opacity-30"
                    >
                      <ArrowUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={!isPro || idx === theme.cardOrder.length - 1}
                      onClick={() => onMoveCard(idx, 1)}
                      aria-label={`Опустить блок ${CARD_LABELS[cardId]}`}
                      className="wn-btn-ghost p-1 rounded cursor-pointer disabled:opacity-30"
                    >
                      <ArrowDown className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
