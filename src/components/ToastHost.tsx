import React from 'react';
import {AlertCircle, AlertTriangle, CheckCircle2, Info, X} from 'lucide-react';
import type {ToastMessage} from '../types/app.ts';

interface ToastHostProps {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

const KIND_META: Record<
  ToastMessage['kind'],
  {icon: React.FC<{className?: string; style?: React.CSSProperties}>; color: string}
> = {
  info: {icon: Info, color: 'var(--wn-muted)'},
  success: {icon: CheckCircle2, color: 'var(--wn-ok)'},
  warning: {icon: AlertTriangle, color: 'var(--wn-warn)'},
  error: {icon: AlertCircle, color: 'var(--wn-err)'},
};

export function ToastHost({toasts, onDismiss}: ToastHostProps) {
  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-[min(380px,calc(100vw-2rem))] pointer-events-none"
      aria-live="polite"
      aria-atomic="false"
    >
      {toasts.map((toast) => {
        const meta = KIND_META[toast.kind];
        const Icon = meta.icon;
        return (
          <div
            key={toast.id}
            role={toast.kind === 'error' ? 'alert' : 'status'}
            className="wn-panel pointer-events-auto flex items-start gap-3 py-3 px-3.5"
            style={{borderColor: 'var(--wn-border-strong)'}}
          >
            <Icon className="w-4 h-4 mt-0.5 shrink-0" style={{color: meta.color}} />
            <div className="min-w-0 flex-1 space-y-0.5">
              <div className="text-sm font-semibold leading-snug">{toast.title}</div>
              {toast.detail ? (
                <div className="text-xs wn-muted leading-snug break-words">{toast.detail}</div>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Закрыть уведомление"
              className="p-1 rounded hover:opacity-80 shrink-0 cursor-pointer"
              style={{color: 'var(--wn-muted)'}}
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
