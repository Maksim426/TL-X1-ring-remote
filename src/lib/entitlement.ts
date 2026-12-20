import type {EntitlementSnapshot, ValidationMode} from '../types/app.ts';

/**
 * Computes a deterministic 16-bit CRC checksum for offline structural format verification.
 * NOTE: This is NOT a cryptographic secret and cannot prevent screenshots or reverse engineering.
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
  if (parts.length < 4) return 'WNL-****-****-****';
  return `${parts[0]}-${parts[1].slice(0, 2)}**-${parts[2].slice(0, 2)}**-****`;
}

export function maskDevice(deviceId: string): string {
  const parts = deviceId.split('-');
  if (parts.length < 5) return 'WNL-DEV-****';
  return `WNL-DEV-${parts[2]}-****-${parts[4]}`;
}

export function verifyOfflineCodeFormat(code: string): boolean {
  const parts = code.split('-');
  if (parts.length !== 4) return false;
  const [prefix, p1, p2, check] = parts;
  if (prefix !== 'WNL0') return false;
  if (!/^[A-Z0-9]{4}$/.test(p1) || !/^[A-Z0-9]{4}$/.test(p2)) return false;
  if (!/^[0-9A-F]{4}$/.test(check)) return false;
  const expected = computeOfflineChecksum(`${prefix}-${p1}-${p2}`);
  return check === expected;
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

export const OFFLINE_WARNING_TEXT =
  'Офлайн-режим проверяет только формат, контрольную сумму и локальный device_id. ' +
  'Клиентская проверка не защищает от фото/слива ключа с экрана и реверс-инжиниринга — ' +
  'для настоящей защиты используйте серверный API-режим.';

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

export const EntitlementService = {
  async checkServerHealth(): Promise<{ok: boolean; allowDevCodes: boolean; configuredCodesCount: number}> {
    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 3500);
      const res = await fetch('/api/entitlement/health', {signal: controller.signal});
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
    offlineBindings: Record<string, OfflineRecord>;
    offlineActiveCode?: string;
    rateLimit: RateLimitState;
  }): Promise<EntitlementSnapshot> {
    const {mode, deviceId, offlineBindings, offlineActiveCode, rateLimit} = params;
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
        message: 'Базовая версия Standard (офлайн-режим проверки).',
        failedAttempts: rateLimit.failures,
        lockoutUntil: rateLimit.lockoutUntil,
      };
    }

    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 4500);
      const res = await fetch(
        `/api/entitlement/status?deviceId=${encodeURIComponent(deviceId)}`,
        {signal: controller.signal},
      );
      clearTimeout(t);
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        return {
          state: 'error',
          mode: 'server',
          deviceId,
          message: body?.message || 'Сервер проверки вернул ошибку. Доступен офлайн-фолбэк.',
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
          'Сервер проверки недоступен. Повторите позже или переключитесь на локальный офлайн-режим.',
        failedAttempts: rateLimit.failures,
        lockoutUntil: rateLimit.lockoutUntil,
      };
    }
  },

  async activate(params: {
    mode: ValidationMode;
    rawCode: string;
    deviceId: string;
    offlineBindings: Record<string, OfflineRecord>;
    rateLimit: RateLimitState;
  }): Promise<{
    snapshot: EntitlementSnapshot;
    nextOfflineBindings?: Record<string, OfflineRecord>;
    nextOfflineActiveCode?: string;
    nextRateLimit: RateLimitState;
  }> {
    const {mode, rawCode, deviceId, offlineBindings, rateLimit} = params;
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
          message: 'Введите код доступа из закрытого поста Boosty (50 ₽).',
        },
        nextRateLimit: nextRL,
      };
    }

    if (mode === 'offline') {
      if (!verifyOfflineCodeFormat(code)) {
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
              : 'Код не прошёл офлайн-проверку формата (ожидается WNL0-XXXX-XXXX-CCCC).',
          },
          nextRateLimit: nextRL,
        };
      }

      const existing = offlineBindings[code];
      if (existing && existing.deviceId !== deviceId) {
        const nextRL = nextRateLimitOnFailure(rateLimit);
        return {
          snapshot: {
            state: 'bound_elsewhere',
            mode: 'offline',
            deviceId,
            maskedCode: existing.maskedCode,
            offlineWarning: true,
            failedAttempts: nextRL.failures,
            lockoutUntil: nextRL.lockoutUntil,
            message: `Код уже привязан к другому локальному устройству (${maskDevice(existing.deviceId)}).`,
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
          message: 'Pro активирован в локальном офлайн-режиме и привязан к этому device_id.',
          failedAttempts: 0,
          lockoutUntil: 0,
        },
        nextOfflineBindings,
        nextOfflineActiveCode: code,
        nextRateLimit: {failures: 0, lockoutUntil: 0},
      };
    }

    // Server mode
    try {
      const controller = new AbortController();
      const t = setTimeout(() => controller.abort(), 5000);
      const res = await fetch('/api/entitlement/activate', {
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
            'Не удалось связаться с сервером проверки. Проверьте соединение или выберите офлайн-режим.',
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
    offlineBindings: Record<string, OfflineRecord>;
    offlineActiveCode?: string;
  }): Promise<{
    snapshot: EntitlementSnapshot;
    nextOfflineBindings?: Record<string, OfflineRecord>;
    clearOfflineActive?: boolean;
  }> {
    const {mode, deviceId, offlineBindings, offlineActiveCode} = params;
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

    try {
      const res = await fetch('/api/entitlement/deactivate', {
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

  async issueDevServerCode(): Promise<{code: string} | {error: string}> {
    try {
      const res = await fetch('/api/entitlement/dev-issue', {method: 'POST'});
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
