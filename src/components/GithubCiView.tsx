import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { GIT_COMMANDS, WORKFLOWS } from '../tlx1/repoMeta';

export function GithubCiView() {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(GIT_COMMANDS).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="mx-auto max-w-[1200px] space-y-10 px-6 py-8">
      <div className="border-b border-[#2a2e35] pb-6">
        <h1 className="font-[var(--font-display)] text-2xl font-semibold tracking-tight text-[#f2f4f7]">
          Автоматическая сборка и релизы на GitHub
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-[#9aa2ae]">
          Все GitHub Actions workflow уже созданы в <span className="font-mono text-[#f2f4f7]">.github/workflows/</span>.
          После отправки кода в GitHub вы получите готовые к скачиванию пакеты для Linux, <span className="font-mono text-[#f2f4f7]">.exe</span> для Windows и <span className="font-mono text-[#f2f4f7]">.apk</span> для Android.
        </p>
      </div>

      {/* Workflows list */}
      <div className="grid gap-5 md:grid-cols-2">
        {WORKFLOWS.map((wf) => (
          <div key={wf.file} className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
            <div className="font-mono text-xs text-[#9aa2ae]">{wf.file}</div>
            <h2 className="mt-2 font-[var(--font-display)] text-base font-semibold text-[#f2f4f7]">
              {wf.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#cbd2dc]">{wf.description}</p>
            <div className="mt-4 space-y-1 border-t border-[#22262c] pt-4 text-xs text-[#9aa2ae]">
              <div>
                <span className="text-[#6b7280]">Триггер: </span>
                {wf.triggers}
              </div>
              <div>
                <span className="text-[#6b7280]">Артефакты: </span>
                <span className="font-mono text-[#d7dde6]">{wf.outputs}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Git push & tag release block */}
      <section className="rounded-xl border border-[#2a2e35] bg-[#15171a] p-6">
        <div className="mb-4 flex items-center justify-between gap-4">
          <div>
            <h2 className="font-[var(--font-display)] text-base font-semibold text-[#f2f4f7]">
              Публикация в GitHub и запуск автосборки
            </h2>
            <p className="mt-1 text-xs text-[#9aa2ae]">
              При отправке тега <span className="font-mono text-[#f2f4f7]">v1.0.0</span> автоматически создаётся GitHub Release с прикреплёнными <span className="font-mono">.deb</span>, <span className="font-mono">.tar.gz</span>, <span className="font-mono">.exe</span>, <span className="font-mono">.apk</span> и контрольными суммами SHA-256.
            </p>
          </div>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border border-[#2a2e35] bg-[#1c1f24] px-3 py-2 text-xs font-medium text-[#f2f4f7] hover:border-[#6b7280]"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Скопировано' : 'Копировать'}
          </button>
        </div>
        <pre className="overflow-x-auto rounded-lg border border-[#2a2e35] bg-[#0e0f11] p-4 font-mono text-xs leading-relaxed text-[#e2e7ef]">
          {GIT_COMMANDS}
        </pre>
      </section>
    </div>
  );
}
