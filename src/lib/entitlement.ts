import type {EntitlementSnapshot, ValidationMode} from '../types/app.ts';

/**
 * Computes a deterministic 16-bit CRC checksum for offline structural format verification.
 * NOTE: Client-side verification cannot prevent screenshots, code leaks, or reverse engineering.
 */
export function computeOfflineChecksum(body: string): string {
  let crc = 0xffff;
  for (let i = 0; i < body.length; i += 1) {
    crc ^= body.charCodeAt(i);
    for (let j = 0; j < 8; j += 1) {
      if ((crc & 1) !== 0) {
        crc = (crc >>> 1) ^ 0xa001;
      } else {
        crc >>>= 1;
      }
    }
  }
  return (crc & 0xffff).toString(16).toUpperCase().padStart(4, '0');
}

/**
 * Produces a stable 4-character alphanumeric fingerprint tag from deviceId so
 * generated WN-XXXX-XXXX-CCCC codes remain bound to the originating device even offline.
 */
export function deviceFingerprintTag(deviceId: string): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let h = 2166136261;
  const src = deviceId.trim().toUpperCase();
  for (let i = 0; i < src.length; i += 1) {
    h ^= src.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  let out = '';
  for (let i = 0; i < 4; i += 1) {
    out += alphabet[(h >>> (i * 5)) % alphabet.length];
  }
  return out;
}

/**
 * Generates a unique device-bound Pro order code: WN-<NONCE>-<DEVFP>-<CRC16>.
 * Used when clicking "Открыть Pro за 20 ₽/мес" to copy into clipboard before visiting Boosty.
 */
export function generateDeviceBoundCode(deviceId: string): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  const bytes = new Uint8Array(4);
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < 4; i += 1) bytes[i] = Math.floor(Math.random() * 256);
  }
  const nonce = Array.from(bytes)
    .map((b) => alphabet[b % alphabet.length])
    .join('');
  const fp = deviceFingerprintTag(deviceId);
  const body = `WN-${nonce}-${fp}`;
  return `${body}-${computeOfflineChecksum(body)}`;
}

export function formatOfflineSampleCode(): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  const a = Array.from(bytes.slice(0, 4))
    .map((b) => alphabet[b % alphabet.length])
    .join('');
  const b = Array.from(bytes.slice(4, 8))
    .map((x) => alphabet[x % alphabet.length])
    .join('');
  const body = `WNL0-${a}-${b}`;
  return `${body}-${computeOfflineChecksum(body)}`;
}

export function normalizeAccessCode(raw: string): string {
  return raw
    .trim()
    .toUpperCase()
    .replace(/[\u2010-\u2015\u2212]/g, '-')
    .replace(/\s+/g, '');
}

export function maskAccessCode(code: string): string {
  const parts = code.split('-');
  if (parts.length < 4) return 'WN-****-****-****';
  return `${parts[0]}-${parts[1].slice(0, 2)}**-${parts[2].slice(0, 2)}**-****`;
}

export function maskDevice(deviceId: string): string {
  const parts = deviceId.split('-');
  if (parts.length < 5) return 'WNL-DEV-****';
  return `WNL-DEV-${parts[2]}-****-${parts[4]}`;
}

/**
 * Verifies offline code structure and CRC-16.
 * For WN-XXXX-FP-CRC codes, also checks whether the embedded fingerprint matches deviceId.
 */
export function verifyOfflineCode(
  code: string,
  deviceId: string,
): {valid: boolean; boundToOtherDevice: boolean} {
  const parts = code.split('-');
  if (parts.length !== 4) return {valid: false, boundToOtherDevice: false};
  const [prefix, p1, p2, check] = parts;
  if (prefix !== 'WNL0' && prefix !== 'WN') return {valid: false, boundToOtherDevice: false};
  if (!/^[A-Z0-9]{4}$/.test(p1) || !/^[A-Z0-9]{4}$/.test(p2)) {
    return {valid: false, boundToOtherDevice: false};
  }
  if (!/^[0-9A-F]{4}$/.test(check)) return {valid: false, boundToOtherDevice: false};
  const expected = computeOfflineChecksum(`${prefix}-${p1}-${p2}`);
  if (check !== expected) return {valid: false, boundToOtherDevice: false};
  if (prefix === 'WN') {
    const myFp = deviceFingerprintTag(deviceId);
    if (p2 !== myFp) return {valid: true, boundToOtherDevice: true};
  }
  return {valid: true, boundToOtherDevice: false};
}

export function verifyOfflineCodeFormat(code: string): boolean {
  const parts = code.split('-');
  if (parts.length !== 4) return false;
  const [prefix, p1, p2, check] = parts;
  if (prefix !== 'WNL0' && prefix !== 'WN') return false;
  if (!/^[A-Z0-9]{4}$/.test(p1) || !/^[A-Z0-9]{4}$/.test(p2)) return false;
  if (!/^[0-9A-F]{4}$/.test(check)) return false;
  return check === computeOfflineChecksum(`${prefix}-${p1}-${p2}`);
}

export async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fallback below
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

export async function readTextFromClipboard(): Promise<{ok: true; text: string} | {ok: false; error: string}> {
  try {
    if (typeof navigator === 'undefined' || !navigator.clipboard?.readText) {
      return {ok: false, error: 'Браузер не поддерживает чтение буфера обмена — вставьте код вручную (Ctrl+V).'};
    }
    const text = await navigator.clipboard.readText();
    return {ok: true, text};
  } catch {
    return {ok: false, error: 'Доступ к буферу обмена отклонён — вставьте код вручную (Ctrl+V).'};
  }
}

export interface OfflineRecord {
  deviceId: string;
  maskedCode: string;
  activatedAt: number;
}

export interface RateLimitState {
  failures: number;
  lockoutUntil: number;
}

export const BOOSTY_CLIPBOARD_REMINDER =
  'Не забудьте вписать код из буфера обмена, чтобы получить премиум';

export const OFFLINE_WARNING_TEXT =
  'Локальная/офлайн-проверка контролирует формат, контрольную сумму и привязку к device_id. ' +
  'Клиентская проверка не защищает от фото/слива ключа с экрана и разбора приложения — ' +
  'для строгой защиты укажите серверный endpoint.';

export function nextRateLimitOnFailure(prev: RateLimitState): RateLimitState {
  const failures = prev.failures + 1;
  let cooldownMs = 0;
  if (failures >= 4) {
    const step = Math.min(failures - 4, 3);
    cooldownMs = [10_000, 25_000, 45_000, 90_000][step];
  }
  return {
    failures,
    lockoutUntil: cooldownMs > 0 ? Date.now() + cooldownMs : 0,
  };
}

export function resolveApiBase(customEndpoint?: string): string {
  const trimmed = (customEndpoint || '').trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  if (trimmed.startsWith('/') || /^https?:\/\//i.test(trimmed)) return trimmed;
  return '';
}

export const EntitlementService = {
  async checkServerHealth(
    customEndpoint?: string,
  ): Promise<{ok: boolean; allowDevCodes: boolean; configuredCodesCount: number}> {
    const base = resolveApiBase(customEndpoint);
    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 3500);
      const res = await fetch(`${base}/api/entitlement/health`, {signal: controller.signal});
      clearTimeout(t);
      if (!res.ok) return {ok: false, allowDevCodes: false, configuredCodesCount: 0};
      const data = await res.json();
      return {
        ok: Boolean(data?.ok),
        allowDevCodes: Boolean(data?.allowDevCodes),
        configuredCodesCount: Number(data?.configuredCodesCount || 0),
      };
    } catch {
      return {ok: false, allowDevCodes: false, configuredCodesCount: 0};
    }
  },

  async checkStatus(params: {
    mode: ValidationMode;
    deviceId: string;
    customEndpoint?: string;
    offlineBindings: Record<string, OfflineRecord>;
    offlineActiveCode?: string;
    rateLimit: RateLimitState;
  }): Promise<EntitlementSnapshot> {
    const {mode, deviceId, customEndpoint, offlineBindings, offlineActiveCode, rateLimit} = params;
    if (mode === 'offline') {
      const bound = offlineActiveCode ? offlineBindings[offlineActiveCode] : undefined;
      if (bound && bound.deviceId === deviceId) {
        return {
          state: 'pro_active',
          mode: 'offline',
          deviceId,
          boundDeviceId: deviceId,
          maskedCode: bound.maskedCode,
          activationCount: 1,
          maxDevices: 1,
          offlineWarning: true,
          message: 'Pro активен в локальном офлайн-режиме (привязан к этому device_id).',
          failedAttempts: rateLimit.failures,
          lockoutUntil: rateLimit.lockoutUntil,
        };
      }
      return {
        state: 'free',
        mode: 'offline',
        deviceId,
        offlineWarning: true,
        message: 'Базовая версия Standard (локальная офлайн-проверка).',
        failedAttempts: rateLimit.failures,
        lockoutUntil: rateLimit.lockoutUntil,
      };
    }

    const base = resolveApiBase(customEndpoint);
    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 4500);
      const res = await fetch(
        `${base}/api/entitlement/status?deviceId=${encodeURIComponent(deviceId)}`,
        {signal: controller.signal},
      );
      clearTimeout(t);
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        return {
          state: 'error',
          mode: 'server',
          deviceId,
          message: body?.message || 'Сервер проверки вернул ошибку. Доступен локальный фолбэк.',
        };
      }
      const data = await res.json();
      return {
        state: data.state || 'free',
        mode: 'server',
        deviceId,
        boundDeviceId: data.boundDeviceId,
        maskedCode: data.maskedCode,
        expiresAt: data.expiresAt ?? null,
        activationCount: data.activationCount,
        maxDevices: data.maxDevices,
        message: data.message || 'Статус проверен сервером.',
        failedAttempts: rateLimit.failures,
        lockoutUntil: rateLimit.lockoutUntil,
      };
    } catch {
      return {
        state: 'error',
        mode: 'server',
        deviceId,
        message:
          'Сервер проверки недоступен. Повторите позже или переключитесь на локальный фолбэк.',
        failedAttempts: rateLimit.failures,
        lockoutUntil: rateLimit.lockoutUntil,
      };
    }
  },

  async activate(params: {
    mode: ValidationMode;
    rawCode: string;
    deviceId: string;
    customEndpoint?: string;
    offlineBindings: Record<string, OfflineRecord>;
    rateLimit: RateLimitState;
  }): Promise<{
    snapshot: EntitlementSnapshot;
    nextOfflineBindings?: Record<string, OfflineRecord>;
    nextOfflineActiveCode?: string;
    nextRateLimit: RateLimitState;
  }> {
    const {mode, rawCode, deviceId, customEndpoint, offlineBindings, rateLimit} = params;
    const now = Date.now();
    if (rateLimit.lockoutUntil > now) {
      const retryAfterMs = rateLimit.lockoutUntil - now;
      return {
        snapshot: {
          state: 'error',
          mode,
          deviceId,
          retryAfterMs,
          failedAttempts: rateLimit.failures,
          lockoutUntil: rateLimit.lockoutUntil,
          offlineWarning: mode === 'offline',
          message: `Ввод временно заблокирован (защита от перебора). Подождите ${Math.ceil(retryAfterMs / 1000)} с.`,
        },
        nextRateLimit: rateLimit,
      };
    }

    const code = normalizeAccessCode(rawCode);
    if (!code) {
      const nextRL = nextRateLimitOnFailure(rateLimit);
      return {
        snapshot: {
          state: 'invalid',
          mode,
          deviceId,
          failedAttempts: nextRL.failures,
          lockoutUntil: nextRL.lockoutUntil,
          offlineWarning: mode === 'offline',
          message: 'Введите или вставьте из буфера код доступа (WN-XXXX-... / WNL0-... / WNL1-...).',
        },
        nextRateLimit: nextRL,
      };
    }

    if (mode === 'offline') {
      const check = verifyOfflineCode(code, deviceId);
      if (!check.valid) {
        const nextRL = nextRateLimitOnFailure(rateLimit);
        const waitSec = nextRL.lockoutUntil > Date.now()
          ? Math.ceil((nextRL.lockoutUntil - Date.now()) / 1000)
          : 0;
        return {
          snapshot: {
            state: 'invalid',
            mode: 'offline',
            deviceId,
            offlineWarning: true,
            failedAttempts: nextRL.failures,
            lockoutUntil: nextRL.lockoutUntil,
            message: waitSec
              ? `Неверный формат или контрольная сумма кода. Ограничение ввода на ${waitSec} с.`
              : 'Код не прошёл локальную проверку формата (WN-XXXX-XXXX-CCCC или WNL0-XXXX-XXXX-CCCC).',
          },
          nextRateLimit: nextRL,
        };
      }

      const existing = offlineBindings[code];
      if (check.boundToOtherDevice || (existing && existing.deviceId !== deviceId)) {
        const nextRL = nextRateLimitOnFailure(rateLimit);
        return {
          snapshot: {
            state: 'bound_elsewhere',
            mode: 'offline',
            deviceId,
            maskedCode: existing?.maskedCode ?? maskAccessCode(code),
            offlineWarning: true,
            failedAttempts: nextRL.failures,
            lockoutUntil: nextRL.lockoutUntil,
            message: existing
              ? `Код уже привязан к другому устройству (${maskDevice(existing.deviceId)}).`
              : 'Этот код WN-… сформирован для другого отпечатка устройства (device_id).',
          },
          nextRateLimit: nextRL,
        };
      }

      const maskedCode = maskAccessCode(code);
      const nextOfflineBindings = {
        ...offlineBindings,
        [code]: existing ?? {deviceId, maskedCode, activatedAt: now},
      };
      return {
        snapshot: {
          state: 'pro_active',
          mode: 'offline',
          deviceId,
          boundDeviceId: deviceId,
          maskedCode,
          activationCount: 1,
          maxDevices: 1,
          offlineWarning: true,
          message: 'Pro активирован в локальном режиме и привязан к этому device_id.',
          failedAttempts: 0,
          lockoutUntil: 0,
        },
        nextOfflineBindings,
        nextOfflineActiveCode: code,
        nextRateLimit: {failures: 0, lockoutUntil: 0},
      };
    }

    // Server mode (built-in /api/entitlement/* or configurable endpoint)
    const base = resolveApiBase(customEndpoint);
    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 5000);
      const res = await fetch(`${base}/api/entitlement/activate`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({code, deviceId}),
        signal: controller.signal,
      });
      clearTimeout(t);
      const data = await res.json().catch(() => ({}));

      if (res.ok && data.state === 'pro_active') {
        return {
          snapshot: {
            state: 'pro_active',
            mode: 'server',
            deviceId,
            boundDeviceId: data.boundDeviceId || deviceId,
            maskedCode: data.maskedCode,
            expiresAt: data.expiresAt ?? null,
            activationCount: data.activationCount,
            maxDevices: data.maxDevices,
            message: data.message || 'Pro-доступ активирован сервером.',
            failedAttempts: 0,
            lockoutUntil: 0,
          },
          nextRateLimit: {failures: 0, lockoutUntil: 0},
        };
      }

      const nextRL =
        data.retryAfterMs && data.retryAfterMs > 0
          ? {failures: data.failedAttempts || rateLimit.failures + 1, lockoutUntil: Date.now() + data.retryAfterMs}
          : nextRateLimitOnFailure(rateLimit);

      return {
        snapshot: {
          state:
            data.state === 'bound_elsewhere'
              ? 'bound_elsewhere'
              : data.state === 'invalid'
                ? 'invalid'
                : 'error',
          mode: 'server',
          deviceId,
          maskedCode: data.maskedCode,
          retryAfterMs: data.retryAfterMs,
          failedAttempts: nextRL.failures,
          lockoutUntil: nextRL.lockoutUntil,
          message: data.message || 'Не удалось активировать код на сервере.',
        },
        nextRateLimit: nextRL,
      };
    } catch {
      return {
        snapshot: {
          state: 'error',
          mode: 'server',
          deviceId,
          message:
            'Не удалось связаться с сервером проверки. Проверьте endpoint или выберите локальный фолбэк.',
          failedAttempts: rateLimit.failures,
          lockoutUntil: rateLimit.lockoutUntil,
        },
        nextRateLimit: rateLimit,
      };
    }
  },

  async deactivate(params: {
    mode: ValidationMode;
    deviceId: string;
    customEndpoint?: string;
    offlineBindings: Record<string, OfflineRecord>;
    offlineActiveCode?: string;
  }): Promise<{
    snapshot: EntitlementSnapshot;
    nextOfflineBindings?: Record<string, OfflineRecord>;
    clearOfflineActive?: boolean;
  }> {
    const {mode, deviceId, customEndpoint, offlineBindings, offlineActiveCode} = params;
    if (mode === 'offline') {
      const next = {...offlineBindings};
      if (offlineActiveCode && next[offlineActiveCode]?.deviceId === deviceId) {
        delete next[offlineActiveCode];
      }
      return {
        snapshot: {
          state: 'free',
          mode: 'offline',
          deviceId,
          offlineWarning: true,
          message: 'Локальная привязка Pro для этого устройства снята.',
        },
        nextOfflineBindings: next,
        clearOfflineActive: true,
      };
    }

    const base = resolveApiBase(customEndpoint);
    try {
      const res = await fetch(`${base}/api/entitlement/deactivate`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({deviceId}),
      });
      const data = await res.json().catch(() => ({}));
      return {
        snapshot: {
          state: 'free',
          mode: 'server',
          deviceId,
          message: data.message || 'Привязка Pro снята.',
        },
      };
    } catch {
      return {
        snapshot: {
          state: 'error',
          mode: 'server',
          deviceId,
          message: 'Ошибка связи с сервером при сбросе привязки.',
        },
      };
    }
  },

  async issueDevServerCode(customEndpoint?: string): Promise<{code: string} | {error: string}> {
    const base = resolveApiBase(customEndpoint);
    try {
      const res = await fetch(`${base}/api/entitlement/dev-issue`, {method: 'POST'});
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data?.code) {
        return {error: data?.message || 'Выпуск тестового кода недоступен.'};
      }
      return {code: String(data.code)};
    } catch {
      return {error: 'Сервер недоступен.'};
    }
  },
};
