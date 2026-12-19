import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { AUDIT_FIXES, PLATFORMS } from '../tlx1/repoMeta';

export function PlatformsView() {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [imgFailed, setImgFailed] = useState(false);

  const copyText = (id: string, text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedId(id);
    window.setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <div className="mx-auto max-w-[1200px] space-y-10 px-6 py-8">
      {/* Hardware showcase hero */}
      <div className="grid items-stretch gap-8 overflow-hidden rounded-xl border border-[#2a2e35] bg-[#15171a] lg:grid-cols-[1.05fr_0.95fr]">
        <div className="flex flex-col justify-center p-8 lg:p-10">
          <p className="text-xs font-medium text-[#9aa2ae]">Миниатюрный Bluetooth-пульт TL-X1</p>
          <h1 className="mt-2 font-[var(--font-display)] text-3xl font-semibold tracking-tight text-[#f2f4f7] [text-wrap:balance]">
            Единый комплекс управления для Linux, Windows и Android
          </h1>
          <p className="mt-4 max-w-xl text-sm leading-relaxed text-[#9aa2ae]">
            Репозиторий разделён на три независимые папки с готовыми приложениями, общим форматом
            конфигурации <span className="font-mono text-[#f2f4f7]">config.toml</span> и автоматическими
            GitHub Actions workflow для сборки пакетов <span className="font-mono text-[#f2f4f7]">.deb</span>,{' '}
            <span className="font-mono text-[#f2f4f7]">.tar.gz</span>,{' '}
            <span className="font-mono text-[#f2f4f7]">.exe</span> и{' '}
            <span className="font-mono text-[#f2f4f7]">.apk</span>.
          </p>
          <div className="mt-6 flex flex-wrap gap-x-5 gap-y-2 border-t border-[#2a2e35] pt-5 text-xs text-[#9aa2ae]">
            <span>linux/ · 12 файлов</span>
            <span>windows/ · 8 файлов</span>
            <span>android/ · 17 файлов</span>
            <span>.github/workflows/ · 4 workflow</span>
          </div>
        </div>
        <div className="relative min-h-[240px] bg-[#0e0f11]">
          {!imgFailed ? (
            <img
              src="/src/assets/images/tlx1_ring_hardware_1797672243642.jpg"
              alt="Миниатюрный Bluetooth-пульт TL-X1"
              referrerPolicy="no-referrer"
              onError={() => setImgFailed(true)}
              className="h-full w-full object-cover object-center"
            />
          ) : (
            <div className="flex h-full items-center justify-center bg-[#15171a] text-sm text-[#9aa2ae]">
              TL-X1 Hardware Controller
            </div>
          )}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#15171a]/70 via-transparent to-transparent lg:from-[#15171a]/45" />
        </div>
      </div>

      {/* Three platform folders */}
      <section>
        <h2 className="mb-5 font-[var(--font-display)] text-xl font-semibold text-[#f2f4f7]">
          Три папки с программами
        </h2>
        <div className="grid gap-6 lg:grid-cols-3">
          {PLATFORMS.map((p) => (
            <article key={p.id} className="flex flex-col rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
              <div className="text-xs font-mono text-[#9aa2ae]">
                {p.folder} · {p.artifact}
              </div>
              <h3 className="mt-2 font-[var(--font-display)] text-lg font-semibold text-[#f2f4f7]">
                {p.title}
              </h3>
              <p className="mt-1 text-xs text-[#9aa2ae]">{p.stack}</p>
              <p className="mt-4 text-sm leading-relaxed text-[#cbd2dc]">{p.summary}</p>

              <ul className="mt-4 space-y-1.5 border-t border-[#22262c] pt-4 text-xs text-[#9aa2ae]">
                {p.capabilities.map((cap) => (
                  <li key={cap} className="leading-snug">
                    — {cap}
                  </li>
                ))}
              </ul>

              <div className="mt-auto pt-5">
                <div className="relative rounded-lg border border-[#2a2e35] bg-[#0e0f11] p-3">
                  <pre className="overflow-x-auto pr-8 font-mono text-[11px] leading-relaxed text-[#d7dde6]">
                    {p.installCmd}
                  </pre>
                  <button
                    type="button"
                    onClick={() => copyText(p.id, p.installCmd)}
                    aria-label="Скопировать команду"
                    className="absolute right-2 top-2 rounded p-1.5 text-[#9aa2ae] hover:bg-[#1c1f24] hover:text-[#f2f4f7]"
                  >
                    {copiedId === p.id ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* Bug-fix audit table */}
      <section>
        <h2 className="mb-4 font-[var(--font-display)] text-xl font-semibold text-[#f2f4f7]">
          Исправления в исходном коде TL-X1
        </h2>
        <div className="overflow-x-auto rounded-xl border border-[#2a2e35] bg-[#15171a]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#2a2e35] text-xs text-[#9aa2ae]">
              <tr>
                <th className="px-5 py-3 font-medium">Модуль</th>
                <th className="px-5 py-3 font-medium">Найденная проблема</th>
                <th className="px-5 py-3 font-medium">Решение</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#22262c]">
              {AUDIT_FIXES.map((row) => (
                <tr key={row.issue} className="hover:bg-[#1c1f24]/60">
                  <td className="whitespace-nowrap px-5 py-3 font-mono text-xs text-[#f2f4f7]">{row.scope}</td>
                  <td className="px-5 py-3 text-xs text-[#cbd2dc]">{row.issue}</td>
                  <td className="px-5 py-3 text-xs text-[#9aa2ae]">{row.fix}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
