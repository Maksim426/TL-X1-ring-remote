import {useCallback, useEffect, useState} from 'react';
import {
  AlertTriangle,
  Check,
  ChevronDown,
  Download,
  ExternalLink,
  Gamepad2,
  Laptop,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Terminal,
  Zap,
} from 'lucide-react';
import {BOOSTY_CLIPBOARD_REMINDER} from '../lib/entitlement.ts';
import {
  BOOSTY_URL,
  PRO_PRICE_RUB,
  RELEASES_API_URL,
  RELEASES_LATEST_URL,
  RELEASES_PAGE_URL,
  RELEASE_REPO_SLUG,
  RELEASE_REPO_URL,
  TLX1_SLOTS,
} from '../lib/defaults.ts';

interface ReleaseAsset {
  name: string;
  size: number;
  downloadUrl: string;
}

interface LatestReleaseInfo {
  status: 'loading' | 'ready' | 'empty' | 'error';
  tagName?: string;
  publishedAt?: string;
  htmlUrl: string;
  assets: ReleaseAsset[];
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '—';
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

function pickAsset(assets: ReleaseAsset[], matcher: (name: string) => boolean): ReleaseAsset | undefined {
  return assets.find((a) => matcher(a.name.toLowerCase()));
}

const FAQ_ITEMS: Array<{q: string; a: string}> = [
  {
    q: 'Какие модели пультов поддерживаются?',
    a: 'Программа создана специально для кнопочного 7-кнопочного Bluetooth-пульта TL-X1 (▲ ◄ ♡ ► ▼, ⏻ и камера). Короткое нажатие срабатывает мгновенно, а удержание вызывает второе назначенное действие.',
  },
  {
    q: 'Откуда скачиваются официальные сборки?',
    a: 'Готовые проверенные сборки (.exe, .sh, .deb, .tar.gz, .apk) автоматически собираются через GitHub Actions и публикуются в разделе Releases репозитория TL-X1-ring-remote вместе с контрольными суммами SHA-256.',
  },
  {
    q: 'Сохранятся ли мои настройки при обновлении?',
    a: 'Да. Общий файл конфигурации config.toml не перезаписывается при обновлении и переносится между Windows, Linux и Android.',
  },
  {
    q: 'Как получить и активировать Pro (20 ₽/мес)?',
    a: 'Оформите подписку на Boosty (20 ₽/мес), привяжите Telegram в настройках Boosty, отправьте /pro боту WeaveNode Lab и вставьте полученный код в разделе «Pro / Boosty» внутри приложения. Код привязывается к одному устройству (device_id).',
  },
  {
    q: 'Подписка на Boosty обязательна?',
    a: 'Нет, базовое приложение Standard (1 пульт TL-X1, все 7 кнопок, готовые режимы и темы) бесплатно навсегда. Подписка 20 ₽/мес открывает Pro-возможности: 2 кольца как один виртуальный геймпад по MAC, калибровку и несколько профилей.',
  },
  {
    q: 'Как проверить подлинность скачанного файла?',
    a: 'К каждому релизу прикреплены файлы SHA256SUMS-windows.txt, SHA256SUMS-linux.txt и SHA256SUMS-android.txt. Сверьте хеш скачанного файла перед установкой.',
  },
];

export function OfficialSiteView() {
  const [release, setRelease] = useState<LatestReleaseInfo>({
    status: 'loading',
    htmlUrl: RELEASES_LATEST_URL,
    assets: [],
  });
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const loadLatestRelease = useCallback(async () => {
    setRelease((prev) => ({...prev, status: 'loading'}));
    try {
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), 5000);
      const res = await fetch(RELEASES_API_URL, {
        headers: {Accept: 'application/vnd.github+json'},
        signal: controller.signal,
      });
      window.clearTimeout(timeout);

      if (res.status === 404) {
        setRelease({status: 'empty', htmlUrl: RELEASES_PAGE_URL, assets: []});
        return;
      }
      if (!res.ok) {
        setRelease({status: 'error', htmlUrl: RELEASES_PAGE_URL, assets: []});
        return;
      }

      const data = await res.json();
      const assets: ReleaseAsset[] = Array.isArray(data?.assets)
        ? data.assets
            .filter(
              (a: unknown): a is {name: string; size: number; browser_download_url: string} =>
                Boolean(
                  a &&
                    typeof a === 'object' &&
                    typeof (a as {name?: unknown}).name === 'string' &&
                    typeof (a as {browser_download_url?: unknown}).browser_download_url === 'string',
                ),
            )
            .map((a: {name: string; size: number; browser_download_url: string}) => ({
              name: a.name,
              size: Number(a.size) || 0,
              downloadUrl: a.browser_download_url,
            }))
        : [];

      setRelease({
        status: 'ready',
        tagName: typeof data?.tag_name === 'string' ? data.tag_name : undefined,
        publishedAt: typeof data?.published_at === 'string' ? data.published_at : undefined,
        htmlUrl: typeof data?.html_url === 'string' ? data.html_url : RELEASES_LATEST_URL,
        assets,
      });
    } catch {
      setRelease({status: 'error', htmlUrl: RELEASES_PAGE_URL, assets: []});
    }
  }, []);

  useEffect(() => {
    void loadLatestRelease();
  }, [loadLatestRelease]);

  const winSetup = pickAsset(release.assets, (n) => n.includes('setup') && n.endsWith('.exe'));
  const winPortable = pickAsset(release.assets, (n) => !n.includes('setup') && n.endsWith('.exe'));
  const linuxInstaller = pickAsset(release.assets, (n) => n.endsWith('-linux-installer.sh'));
  const linuxDeb = pickAsset(release.assets, (n) => n.endsWith('.deb'));
  const linuxTar = pickAsset(release.assets, (n) => n.endsWith('.tar.gz'));
  const androidApk = pickAsset(release.assets, (n) => n.endsWith('.apk'));
  const shaFiles = release.assets.filter((a) => a.name.toUpperCase().startsWith('SHA256SUMS'));

  return (
    <div className="space-y-10 sm:space-y-12 pb-12">
      {/* Hero */}
      <section className="pt-4 sm:pt-8">
        <div className="grid lg:grid-cols-[1.25fr_0.75fr] gap-8 lg:gap-12 items-center">
          <div className="space-y-5">
            <div className="text-xs uppercase tracking-[0.16em] wn-muted wn-tabular">
              WeaveNode Lab · TL-X1 Ring Remote
              {release.tagName ? ` · ${release.tagName}` : ''}
            </div>

            <h1
              className="text-3xl sm:text-5xl font-bold tracking-tight leading-[1.08]"
              style={{fontFamily: 'var(--font-display)'}}
            >
              Управление пультом TL-X1 на Windows, Linux и Android
            </h1>

            <p className="text-sm sm:text-base wn-muted leading-relaxed max-w-xl">
              Лёгкая программа для 7-кнопочного Bluetooth-пульта <strong style={{color: 'var(--wn-text)'}}>TL-X1</strong>.
              Мгновенное срабатывание на клик, отдельное действие на удержание и единый файл настроек{' '}
              <code className="wn-tabular">config.toml</code> на всех устройствах.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <a href="#downloads" className="wn-btn wn-btn-primary py-2.5 px-5">
                <Download className="w-4 h-4" />
                Скачать последнюю версию
              </a>
              <a href="#install" className="wn-btn py-2.5 px-4">
                Инструкция по установке
              </a>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs wn-muted">
              <span>Windows 10 / 11</span>
              <span>Linux (Hyprland, GNOME, KDE, X11)</span>
              <span>Android 8.0+</span>
              <span>Автор: Максим Полиенко</span>
            </div>
          </div>

          {/* Static clean hardware reference */}
          <div className="wn-panel p-6 space-y-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">Поддерживаемая модель</span>
              <span className="wn-muted wn-tabular">TL-X1 · 7 кнопок</span>
            </div>

            <div className="grid grid-cols-3 gap-2.5 justify-items-center max-w-[250px] mx-auto py-1">
              <div />
              {(['up'] as const).map((id) => {
                const s = TLX1_SLOTS.find((x) => x.id === id)!;
                return (
                  <div
                    key={id}
                    className="wn-sub w-[72px] h-14 flex flex-col items-center justify-center gap-0.5"
                  >
                    <span className="text-base leading-none">{s.glyph}</span>
                    <span className="text-[10px] wn-muted">{s.label}</span>
                  </div>
                );
              })}
              <div />

              {(['left', 'center', 'right'] as const).map((id) => {
                const s = TLX1_SLOTS.find((x) => x.id === id)!;
                return (
                  <div
                    key={id}
                    className={`wn-sub w-[72px] h-14 flex flex-col items-center justify-center gap-0.5 ${id === 'center' ? 'rounded-full' : ''}`}
                    style={id === 'center' ? {borderColor: 'var(--wn-border-strong)'} : undefined}
                  >
                    <span className="text-base leading-none">{s.glyph}</span>
                    <span className="text-[10px] wn-muted">{id === 'center' ? 'Центр' : s.label}</span>
                  </div>
                );
              })}

              <div />
              {(['down'] as const).map((id) => {
                const s = TLX1_SLOTS.find((x) => x.id === id)!;
                return (
                  <div
                    key={id}
                    className="wn-sub w-[72px] h-14 flex flex-col items-center justify-center gap-0.5"
                  >
                    <span className="text-base leading-none">{s.glyph}</span>
                    <span className="text-[10px] wn-muted">{s.label}</span>
                  </div>
                );
              })}
              <div />

              {(['power'] as const).map((id) => {
                const s = TLX1_SLOTS.find((x) => x.id === id)!;
                return (
                  <div
                    key={id}
                    className="wn-sub w-[72px] h-12 mt-1 flex flex-col items-center justify-center gap-0.5"
                  >
                    <span className="text-sm leading-none">{s.glyph}</span>
                    <span className="text-[10px] wn-muted">{s.label}</span>
                  </div>
                );
              })}
              <div />
              {(['camera'] as const).map((id) => {
                const s = TLX1_SLOTS.find((x) => x.id === id)!;
                return (
                  <div
                    key={id}
                    className="wn-sub w-[72px] h-12 mt-1 flex flex-col items-center justify-center gap-0.5"
                  >
                    <span className="text-xs leading-none wn-tabular">{s.glyph}</span>
                    <span className="text-[10px] wn-muted">{s.label}</span>
                  </div>
                );
              })}
            </div>

            <div className="pt-3 border-t wn-divider text-xs wn-muted text-center">
              Короткое нажатие — основное действие. Удержание — второй слой или смена режима.
            </div>
          </div>
        </div>
      </section>

      {/* Downloads */}
      <section id="downloads" className="wn-panel p-6 sm:p-8 space-y-5 scroll-mt-20">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Скачать
            </h2>
            <p className="text-xs wn-muted mt-1">
              Релизы публикуются в{' '}
              <a
                href={RELEASE_REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="underline underline-offset-4 wn-tabular"
              >
                {RELEASE_REPO_SLUG}
              </a>
              {release.status === 'ready' && release.tagName ? (
                <span className="ml-2 wn-tabular">
                  · Версия {release.tagName}
                  {release.publishedAt
                    ? ` от ${new Date(release.publishedAt).toLocaleDateString('ru-RU')}`
                    : ''}
                </span>
              ) : null}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="wn-btn text-xs py-1.5"
              onClick={() => void loadLatestRelease()}
              disabled={release.status === 'loading'}
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${release.status === 'loading' ? 'animate-spin' : ''}`}
              />
              Обновить
            </button>
            <a
              href={release.htmlUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="wn-btn text-xs py-1.5"
            >
              Все релизы на GitHub
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>

        {release.status === 'empty' ? (
          <div className="wn-sub p-4 text-xs wn-muted leading-relaxed">
            Первый релиз ещё готовится. После публикации в{' '}
            <code className="wn-tabular">{RELEASE_REPO_SLUG}</code> здесь автоматически появятся
            прямые ссылки на `.exe`, `.sh`, `.deb`, `.tar.gz` и `.apk`.
          </div>
        ) : null}

        {release.status === 'error' ? (
          <div className="wn-sub p-4 text-xs wn-muted leading-relaxed">
            Не удалось автоматически загрузить список файлов с GitHub. Перейдите по кнопке «Все
            релизы на GitHub», чтобы скачать нужную сборку напрямую.
          </div>
        ) : null}

        <div className="grid md:grid-cols-3 gap-4">
          {/* Windows */}
          <div className="wn-sub p-5 flex flex-col justify-between gap-5">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-base">
                  <Laptop className="w-4 h-4 shrink-0" />
                  Windows
                </div>
                <span className="text-xs wn-muted wn-tabular">10 / 11</span>
              </div>
              <p className="text-xs wn-muted leading-relaxed">
                Установщик с ярлыком в меню «Пуск», системным треем и автозапуском либо портативный
                `.exe` без установки.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <a
                href={winSetup?.downloadUrl ?? release.htmlUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="wn-btn wn-btn-primary text-xs justify-between py-2.5"
              >
                <span>Setup-установщик (.exe)</span>
                <span className="wn-tabular opacity-80">
                  {winSetup ? formatBytes(winSetup.size) : '→'}
                </span>
              </a>
              <a
                href={winPortable?.downloadUrl ?? release.htmlUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="wn-btn text-xs justify-between"
              >
                <span>Портативная версия (.exe)</span>
                <span className="wn-tabular wn-muted">
                  {winPortable ? formatBytes(winPortable.size) : '→'}
                </span>
              </a>
            </div>
          </div>

          {/* Linux */}
          <div className="wn-sub p-5 flex flex-col justify-between gap-5">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-base">
                  <Terminal className="w-4 h-4 shrink-0" />
                  Linux
                </div>
                <span className="text-xs wn-muted wn-tabular">.sh / .deb</span>
              </div>
              <p className="text-xs wn-muted leading-relaxed">
                Фоновый демон <code className="wn-tabular">ringd</code> (evdev/uinput) и интерфейс
                GTK4 для Hyprland, GNOME, KDE, Sway и X11.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <a
                href={linuxInstaller?.downloadUrl ?? release.htmlUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="wn-btn wn-btn-primary text-xs justify-between py-2.5"
              >
                <span>Универсальный установщик (.sh)</span>
                <span className="wn-tabular opacity-80">
                  {linuxInstaller ? formatBytes(linuxInstaller.size) : '→'}
                </span>
              </a>
              <div className="grid grid-cols-2 gap-2">
                <a
                  href={linuxDeb?.downloadUrl ?? release.htmlUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="wn-btn text-xs justify-between px-2.5"
                >
                  <span>.deb</span>
                  <span className="wn-tabular wn-muted">
                    {linuxDeb ? formatBytes(linuxDeb.size) : '→'}
                  </span>
                </a>
                <a
                  href={linuxTar?.downloadUrl ?? release.htmlUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="wn-btn text-xs justify-between px-2.5"
                >
                  <span>.tar.gz</span>
                  <span className="wn-tabular wn-muted">
                    {linuxTar ? formatBytes(linuxTar.size) : '→'}
                  </span>
                </a>
              </div>
            </div>
          </div>

          {/* Android */}
          <div className="wn-sub p-5 flex flex-col justify-between gap-5">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-base">
                  <Smartphone className="w-4 h-4 shrink-0" />
                  Android
                </div>
                <span className="text-xs wn-muted wn-tabular">8.0+</span>
              </div>
              <p className="text-xs wn-muted leading-relaxed">
                Приложение на Kotlin + Jetpack Compose с <code className="wn-tabular">AccessibilityService</code>,
                антидребезгом и импортом конфига.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <a
                href={androidApk?.downloadUrl ?? release.htmlUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="wn-btn wn-btn-primary text-xs justify-between py-2.5"
              >
                <span>Скачать APK</span>
                <span className="wn-tabular opacity-80">
                  {androidApk ? formatBytes(androidApk.size) : '→'}
                </span>
              </a>
              <div className="text-[11px] wn-muted text-center pt-1">
                Для установки включите «Неизвестные источники».
              </div>
            </div>
          </div>
        </div>

        {shaFiles.length > 0 ? (
          <div className="pt-2 border-t wn-divider flex flex-wrap items-center gap-3 text-xs wn-muted">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5" />
              SHA-256:
            </span>
            {shaFiles.map((file) => (
              <a
                key={file.name}
                href={file.downloadUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="underline underline-offset-4 wn-tabular"
              >
                {file.name}
              </a>
            ))}
          </div>
        ) : null}
      </section>

      {/* About / Features */}
      <section id="features" className="space-y-4 scroll-mt-20">
        <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
          О программе
        </h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              icon: Zap,
              title: 'Мгновенное нажатие',
              text: 'Декодер HID распознаёт все 7 кнопок TL-X1 сразу в момент нажатия, без ожидания отпускания.',
            },
            {
              icon: Terminal,
              title: 'Один конфиг на все ОС',
              text: 'Общий файл config.toml совместим между Windows, Linux и Android — удобно переносить профили.',
            },
            {
              icon: Gamepad2,
              title: 'Два кольца (Pro)',
              text: 'Раздельная привязка двух пультов по MAC-адресу: одинаковый жест с разных рук даёт разные кнопки.',
            },
            {
              icon: ShieldCheck,
              title: 'Проверенные релизы',
              text: 'Автоматическая сборка через GitHub Actions с контрольными суммами SHA-256. Без мусора и рекламы.',
            },
          ].map(({icon: Icon, title, text}) => (
            <div key={title} className="wn-panel p-5 space-y-2.5">
              <Icon className="w-4 h-4" />
              <h3 className="text-sm font-semibold">{title}</h3>
              <p className="text-xs wn-muted leading-relaxed">{text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Step-by-step Pro guide */}
      <section id="pro-guide" className="wn-panel p-6 sm:p-8 space-y-5 scroll-mt-20">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1 max-w-2xl">
            <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Как получить Pro ({PRO_PRICE_RUB} ₽/мес)
            </h2>
            <p className="text-xs sm:text-sm wn-muted leading-relaxed">
              Этот сайт нужен только для скачивания программы. Подписка оформляется на Boosty, а
              персональный код доступа выдаётся и проверяется автоматически через Telegram-бот.
            </p>
          </div>
          <a
            href={BOOSTY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="wn-btn wn-btn-primary text-xs py-2.5 px-4"
          >
            Оформить на Boosty ({PRO_PRICE_RUB} ₽/мес)
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          {[
            {
              step: '01',
              title: 'Оформите подписку',
              text: `Перейдите на Boosty и подключите тариф Pro за ${PRO_PRICE_RUB} ₽/мес.`,
            },
            {
              step: '02',
              title: 'Привяжите Telegram',
              text: 'В настройках аккаунта Boosty подключите Telegram — вы попадёте в закрытый канал.',
            },
            {
              step: '03',
              title: 'Получите код у бота',
              text: 'Отправьте команду /pro в Telegram-боте WeaveNode Lab и скопируйте ваш код.',
            },
            {
              step: '04',
              title: 'Активируйте в приложении',
              text: 'Откройте раздел «Pro / Boosty» в программе, вставьте код из буфера и нажмите «Активировать».',
            },
          ].map((item) => (
            <div key={item.step} className="wn-sub p-4 space-y-2">
              <div className="text-[11px] font-semibold wn-tabular wn-muted">{item.step}</div>
              <h3 className="text-sm font-semibold">{item.title}</h3>
              <p className="text-xs wn-muted leading-relaxed">{item.text}</p>
            </div>
          ))}
        </div>

        <div
          className="wn-sub p-3.5 flex items-start gap-2.5 text-xs"
          style={{borderColor: 'var(--wn-warn)'}}
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" style={{color: 'var(--wn-warn)'}} />
          <div className="space-y-0.5 leading-relaxed">
            <div className="font-semibold">{BOOSTY_CLIPBOARD_REMINDER}</div>
            <div className="wn-muted">
              Один код привязывается к одному устройству (<code className="wn-tabular">device_id</code>).
              При отмене подписки на Boosty и выходе из канала доступ автоматически отзывается.
            </div>
          </div>
        </div>
      </section>

      {/* Standard vs Pro */}
      <section id="plans" className="wn-panel p-6 sm:p-8 space-y-5 scroll-mt-20">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
              Standard и Pro ({PRO_PRICE_RUB} ₽/мес)
            </h2>
            <p className="text-xs wn-muted mt-1">
              Базовая версия бесплатна навсегда. Подписка Pro ({PRO_PRICE_RUB} ₽/мес) оформляется на Boosty.
            </p>
          </div>
          <a
            href={BOOSTY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="wn-btn wn-btn-primary text-xs py-2 px-4"
          >
            Подписка на Boosty ({PRO_PRICE_RUB} ₽/мес)
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          <div className="wn-sub p-5 space-y-3">
            <div className="flex items-baseline justify-between">
              <h3 className="text-base font-semibold">Standard</h3>
              <span className="text-sm font-semibold wn-tabular">Бесплатно</span>
            </div>
            <ul className="space-y-2 text-xs wn-muted">
              {[
                '1 пульт TL-X1 (все 7 кнопок, клик и удержание)',
                'Базовый профиль и готовые режимы (Медиа, Стрелки, Окна)',
                'Оформление, темы и упрощённый режим UI',
                'Все официальные релизы для Windows, Linux и Android',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="wn-sub p-5 space-y-3" style={{borderColor: 'var(--wn-accent)'}}>
            <div className="flex items-baseline justify-between">
              <h3 className="text-base font-semibold">Pro</h3>
              <span className="text-sm font-semibold wn-tabular">{PRO_PRICE_RUB} ₽/мес · Boosty</span>
            </div>
            <ul className="space-y-2 text-xs">
              {[
                '2 кольца как один виртуальный геймпад (по MAC-адресу)',
                'Калибровка с защитой от дубликата и смены MAC',
                'Несколько профилей, тонкие пороги, мёртвая зона и антидребезг',
                'Резервный режим на 1 кольце, расширенные темы и JSON экспорт',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{color: 'var(--wn-ok)'}} />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Install Steps */}
      <section id="install" className="space-y-4 scroll-mt-20">
        <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
          Быстрая установка
        </h2>
        <div className="grid md:grid-cols-3 gap-4 text-xs">
          <div className="wn-panel p-5 space-y-2">
            <h3 className="text-sm font-semibold">Windows 10 / 11</h3>
            <p className="wn-muted leading-relaxed">
              1. Подключите пульт TL-X1 по Bluetooth.<br />
              2. Запустите <code className="wn-tabular">TL-X1-RingRemote-Setup-Windows.exe</code>.<br />
              3. Настройте действия в окне программы или через значок в трее.
            </p>
          </div>
          <div className="wn-panel p-5 space-y-2">
            <h3 className="text-sm font-semibold">Linux</h3>
            <p className="wn-muted leading-relaxed">
              1. Выполните <code className="wn-tabular">chmod +x tl-x1-*-linux-installer.sh</code> и запустите.<br />
              2. Либо установите пакет <code className="wn-tabular">.deb</code> на Debian/Ubuntu.<br />
              3. Перелогиньтесь при необходимости для доступа к <code className="wn-tabular">uinput</code>.
            </p>
          </div>
          <div className="wn-panel p-5 space-y-2">
            <h3 className="text-sm font-semibold">Android 8.0+</h3>
            <p className="wn-muted leading-relaxed">
              1. Скачайте и установите <code className="wn-tabular">TL-X1-RingRemote-Android.apk</code>.<br />
              2. Включите службу спецвозможностей для приложения.<br />
              3. Подключите пульт TL-X1 по Bluetooth и выберите режим.
            </p>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="wn-panel p-6 sm:p-8 space-y-3 scroll-mt-20">
        <h2 className="text-2xl font-semibold" style={{fontFamily: 'var(--font-display)'}}>
          Частые вопросы
        </h2>
        <div className="divide-y wn-divider">
          {FAQ_ITEMS.map((item, idx) => {
            const expanded = openFaq === idx;
            return (
              <div key={item.q} className="py-3.5">
                <button
                  type="button"
                  onClick={() => setOpenFaq(expanded ? null : idx)}
                  aria-expanded={expanded}
                  className="w-full flex items-center justify-between gap-3 text-left text-sm font-medium cursor-pointer"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`w-4 h-4 shrink-0 transition-transform ${expanded ? 'rotate-180' : ''}`}
                    style={{color: 'var(--wn-muted)'}}
                  />
                </button>
                {expanded ? (
                  <p className="text-xs wn-muted leading-relaxed pt-2 pr-6">{item.a}</p>
                ) : null}
              </div>
            );
          })}
        </div>
      </section>

      {/* Footer */}
      <footer className="pt-6 border-t wn-divider flex flex-wrap items-center justify-between gap-3 text-xs wn-muted">
        <span>© 2026 Максим Полиенко · WeaveNode Lab</span>
        <div className="flex flex-wrap items-center gap-5">
          <a
            href={RELEASE_REPO_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="hover:underline underline-offset-4"
          >
            GitHub Releases
          </a>
          <a
            href={BOOSTY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="hover:underline underline-offset-4"
          >
            Boosty ({PRO_PRICE_RUB} ₽/мес)
          </a>
        </div>
      </footer>
    </div>
  );
}
