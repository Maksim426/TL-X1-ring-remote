import {useEffect, useState} from 'react';
import {ExternalLink, Moon, Sun} from 'lucide-react';
import {BOOSTY_URL, DEFAULT_THEME, PRO_PRICE_RUB, THEME_PRESETS} from './lib/defaults.ts';
import {applyThemeToDocument} from './lib/storage.ts';
import {ErrorBoundary} from './components/ErrorBoundary.tsx';
import {OfficialSiteView} from './components/OfficialSiteView.tsx';

const THEME_STORAGE_KEY = 'weavenode_site_theme';

export default function App() {
  const [isDark, setIsDark] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === 'light') return false;
      if (saved === 'dark') return true;
    } catch {
      // ignore storage errors
    }
    return true;
  });

  useEffect(() => {
    const preset = isDark ? THEME_PRESETS.monochrome : THEME_PRESETS.paper;
    applyThemeToDocument({
      ...DEFAULT_THEME,
      presetId: preset.id,
      accentColor: preset.accent,
      radius: preset.defaultRadius,
      density: preset.defaultDensity,
    });
    try {
      localStorage.setItem(THEME_STORAGE_KEY, isDark ? 'dark' : 'light');
    } catch {
      // ignore storage errors
    }
  }, [isDark]);

  return (
    <ErrorBoundary>
      <div
        className="min-h-screen flex flex-col"
        style={{backgroundColor: 'var(--wn-bg)', color: 'var(--wn-text)'}}
      >
        {/* Clean single-row website header */}
        <header
          className="sticky top-0 z-30 border-b backdrop-blur-sm"
          style={{
            backgroundColor: 'var(--wn-surface)',
            borderColor: 'var(--wn-border)',
          }}
        >
          <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-4">
            <a
              href="#top"
              className="flex items-center gap-2.5 shrink-0 font-bold text-sm sm:text-base tracking-tight"
              style={{fontFamily: 'var(--font-display)'}}
            >
              <span
                className="w-2.5 h-2.5 rounded-full shrink-0"
                style={{backgroundColor: 'var(--wn-accent)'}}
              />
              WeaveNode Lab
            </a>

            <nav aria-label="Навигация" className="hidden sm:flex items-center gap-5 text-xs wn-muted">
              <a href="#downloads" className="hover:underline underline-offset-4 whitespace-nowrap">
                Скачать
              </a>
              <a href="#features" className="hover:underline underline-offset-4 whitespace-nowrap">
                О программе
              </a>
              <a href="#plans" className="hover:underline underline-offset-4 whitespace-nowrap">
                Standard и Pro
              </a>
              <a href="#install" className="hover:underline underline-offset-4 whitespace-nowrap">
                Установка
              </a>
              <a href="#faq" className="hover:underline underline-offset-4 whitespace-nowrap">
                FAQ
              </a>
            </nav>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setIsDark((prev) => !prev)}
                aria-label={isDark ? 'Включить светлую тему' : 'Включить тёмную тему'}
                className="wn-btn wn-btn-ghost p-2"
              >
                {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              </button>
              <a
                href={BOOSTY_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="wn-btn text-xs py-1.5 px-3"
              >
                Boosty · {PRO_PRICE_RUB} ₽
                <ExternalLink className="w-3 h-3" />
              </a>
            </div>
          </div>
        </header>

        <main id="top" className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 pt-4">
          <OfficialSiteView />
        </main>
      </div>
    </ErrorBoundary>
  );
}
