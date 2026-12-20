import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import dotenv from 'dotenv';
import express, {type Request, type Response} from 'express';
import {createServer as createViteServer} from 'vite';

dotenv.config();

const PORT = Number(process.env.PORT || 3000);
const IS_PROD = process.env.NODE_ENV === 'production';
const ALLOW_DEV_CODES =
  process.env.WEAVENODE_ALLOW_DEV_CODES === 'true' ||
  (!IS_PROD && process.env.WEAVENODE_ALLOW_DEV_CODES !== 'false');

// Keep signing secret exclusively on the server; fall back to ephemeral random bytes in memory.
const SIGNING_SECRET =
  process.env.WEAVENODE_PRO_SIGNING_SECRET?.trim() ||
  crypto.randomBytes(32).toString('hex');

// Admin token protects server-to-server code issuance/revocation (e.g. from the Boosty Telegram bot).
const ADMIN_TOKEN = process.env.WEAVENODE_ADMIN_TOKEN?.trim() || '';

const DATA_DIR = path.resolve(process.cwd(), 'data');
const STORE_PATH = path.resolve(DATA_DIR, 'entitlements.json');
if (!STORE_PATH.startsWith(DATA_DIR + path.sep)) {
  throw new Error('Invalid entitlement store path');
}

interface StoredActivation {
  codeHash: string;
  maskedCode: string;
  boundDevices: string[];
  maxDevices: number;
  createdAt: number;
  expiresAt: number | null;
  source: 'env' | 'signed' | 'dev_issue' | 'bot_issue';
  ownerId?: string;
  revoked?: boolean;
}

interface RateBucket {
  failures: number;
  lockoutUntil: number;
  lastAttemptAt: number;
}

interface StoreData {
  activations: Record<string, StoredActivation>;
}

const CODE_REGEX = /^[A-Z0-9]{3,5}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4,8}$/;
const DEVICE_ID_REGEX = /^WNL-DEV-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/;
const OWNER_ID_REGEX = /^[a-z0-9_:-]{3,64}$/i;

const rateLimits = new Map<string, RateBucket>();

function sha256(value: string): string {
  return crypto.createHash('sha256').update(value).digest('hex');
}

function hmacSignature(payload: string): string {
  return crypto
    .createHmac('sha256', SIGNING_SECRET)
    .update(payload)
    .digest('hex')
    .slice(0, 8)
    .toUpperCase();
}

function safeEqual(a: string, b: string): boolean {
  const bufA = Buffer.from(a);
  const bufB = Buffer.from(b);
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

function normalizeCode(raw: unknown): string {
  return typeof raw === 'string'
    ? raw
        .trim()
        .toUpperCase()
        .replace(/[\u2010-\u2015\u2212]/g, '-')
    : '';
}

function normalizeDeviceId(raw: unknown): string {
  return typeof raw === 'string' ? raw.trim().toUpperCase() : '';
}

function maskCode(code: string): string {
  const parts = code.split('-');
  if (parts.length < 4) return 'WNL-****-****-****';
  return `${parts[0]}-${parts[1].slice(0, 2)}**-${parts[2].slice(0, 2)}**-****`;
}

function maskDeviceId(deviceId: string): string {
  const parts = deviceId.split('-');
  if (parts.length < 5) return 'WNL-DEV-****';
  return `WNL-DEV-${parts[2]}-****-${parts[4]}`;
}

function readStore(): StoreData {
  try {
    if (!fs.existsSync(STORE_PATH)) return {activations: {}};
    const parsed = JSON.parse(fs.readFileSync(STORE_PATH, 'utf-8')) as Partial<StoreData>;
    if (parsed && typeof parsed.activations === 'object' && parsed.activations !== null) {
      return {activations: parsed.activations};
    }
  } catch {
    // Recover gracefully if store file is malformed
  }
  return {activations: {}};
}

function writeStore(data: StoreData): void {
  fs.mkdirSync(DATA_DIR, {recursive: true});
  const tmpPath = path.resolve(DATA_DIR, `entitlements.${process.pid}.${Date.now()}.tmp`);
  if (!tmpPath.startsWith(DATA_DIR + path.sep)) return;
  fs.writeFileSync(tmpPath, JSON.stringify(data, null, 2), 'utf-8');
  fs.renameSync(tmpPath, STORE_PATH);
}

function getEnvCodeSet(): Set<string> {
  const raw = process.env.WEAVENODE_PRO_CODES || '';
  return new Set(
    raw
      .split(',')
      .map((s) => normalizeCode(s))
      .filter((s) => s.length >= 8),
  );
}

function verifyServerSignedCode(code: string): boolean {
  const parts = code.split('-');
  if (parts.length !== 4 || parts[0] !== 'WNL1') return false;
  if (parts[3].length !== 8) return false;
  const body = `${parts[0]}-${parts[1]}-${parts[2]}`;
  const expected = hmacSignature(body);
  return safeEqual(parts[3], expected);
}

function issueServerSignedCode(): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  const pick = (len: number) => {
    const bytes = crypto.randomBytes(len);
    let out = '';
    for (let i = 0; i < len; i += 1) {
      out += alphabet[bytes[i] % alphabet.length];
    }
    return out;
  };
  const body = `WNL1-${pick(4)}-${pick(4)}`;
  return `${body}-${hmacSignature(body)}`;
}

function getClientKey(req: Request, deviceId: string): string {
  const ip =
    (typeof req.headers['x-forwarded-for'] === 'string'
      ? req.headers['x-forwarded-for'].split(',')[0].trim()
      : '') ||
    req.socket.remoteAddress ||
    'unknown';
  return `${ip}::${deviceId || 'anon'}`;
}

function checkRateLimit(key: string): {blocked: boolean; retryAfterMs: number; failures: number} {
  const now = Date.now();
  const bucket = rateLimits.get(key);
  if (!bucket) return {blocked: false, retryAfterMs: 0, failures: 0};
  if (bucket.lockoutUntil > now) {
    return {blocked: true, retryAfterMs: bucket.lockoutUntil - now, failures: bucket.failures};
  }
  if (now - bucket.lastAttemptAt > 10 * 60_000) {
    rateLimits.delete(key);
    return {blocked: false, retryAfterMs: 0, failures: 0};
  }
  return {blocked: false, retryAfterMs: 0, failures: bucket.failures};
}

function registerFailure(key: string): {retryAfterMs: number; failures: number} {
  const now = Date.now();
  const prev = rateLimits.get(key) ?? {failures: 0, lockoutUntil: 0, lastAttemptAt: now};
  const failures = prev.failures + 1;
  let cooldownMs = 0;
  if (failures >= 5) {
    const step = Math.min(failures - 5, 3);
    cooldownMs = [15_000, 30_000, 60_000, 120_000][step];
  }
  const bucket: RateBucket = {
    failures,
    lockoutUntil: cooldownMs ? now + cooldownMs : 0,
    lastAttemptAt: now,
  };
  rateLimits.set(key, bucket);
  return {retryAfterMs: cooldownMs, failures};
}

function clearFailures(key: string): void {
  rateLimits.delete(key);
}

async function startServer() {
  const app = express();
  app.set('trust proxy', 1);
  app.use(express.json({limit: '32kb'}));

  app.get('/api/entitlement/health', (_req: Request, res: Response) => {
    const envCodes = getEnvCodeSet();
    res.json({
      ok: true,
      mode: 'server',
      allowDevCodes: ALLOW_DEV_CODES,
      configuredCodesCount: envCodes.size,
      priceRub: 50,
    });
  });

  app.get('/api/entitlement/status', (req: Request, res: Response) => {
    const deviceId = normalizeDeviceId(req.query.deviceId);
    if (!DEVICE_ID_REGEX.test(deviceId)) {
      res.status(400).json({state: 'error', message: 'Некорректный идентификатор устройства.'});
      return;
    }
    const store = readStore();
    const record = Object.values(store.activations).find(
      (entry) => !entry.revoked && entry.boundDevices.includes(deviceId),
    );
    if (!record) {
      res.json({
        state: 'free',
        mode: 'server',
        deviceId,
        message: 'Активна базовая версия Standard.',
      });
      return;
    }
    if (record.expiresAt && record.expiresAt < Date.now()) {
      res.json({
        state: 'invalid',
        mode: 'server',
        deviceId,
        message: 'Срок действия кода доступа истёк.',
      });
      return;
    }
    res.json({
      state: 'pro_active',
      mode: 'server',
      deviceId,
      boundDeviceId: deviceId,
      maskedCode: record.maskedCode,
      expiresAt: record.expiresAt,
      activationCount: record.boundDevices.length,
      maxDevices: record.maxDevices,
      message: 'Pro-доступ подтверждён сервером и привязан к этому устройству.',
    });
  });

  app.post('/api/entitlement/activate', (req: Request, res: Response) => {
    const code = normalizeCode(req.body?.code);
    const deviceId = normalizeDeviceId(req.body?.deviceId);
    const rateKey = getClientKey(req, deviceId);

    const limit = checkRateLimit(rateKey);
    if (limit.blocked) {
      res.status(429).json({
        state: 'error',
        mode: 'server',
        retryAfterMs: limit.retryAfterMs,
        failedAttempts: limit.failures,
        message: `Слишком много неверных попыток. Повторите через ${Math.ceil(limit.retryAfterMs / 1000)} с.`,
      });
      return;
    }

    if (!DEVICE_ID_REGEX.test(deviceId)) {
      res.status(400).json({
        state: 'error',
        mode: 'server',
        message: 'Некорректный формат device_id.',
      });
      return;
    }

    if (!CODE_REGEX.test(code)) {
      const fail = registerFailure(rateKey);
      res.status(400).json({
        state: 'invalid',
        mode: 'server',
        retryAfterMs: fail.retryAfterMs,
        failedAttempts: fail.failures,
        message: fail.retryAfterMs
          ? `Неверный формат кода. Ввод временно ограничен на ${Math.ceil(fail.retryAfterMs / 1000)} с.`
          : 'Неверный формат кода доступа. Ожидается вид WNL1-XXXX-XXXX-XXXXXXXX.',
      });
      return;
    }

    const store = readStore();
    const codeHash = sha256(code);
    const existing = store.activations[codeHash];
    const envCodes = getEnvCodeSet();

    let source: StoredActivation['source'] | null = null;
    if (existing) {
      source = existing.source;
    } else if (envCodes.has(code)) {
      source = 'env';
    } else if (verifyServerSignedCode(code)) {
      source = 'signed';
    }

    if (!source) {
      const fail = registerFailure(rateKey);
      res.status(403).json({
        state: 'invalid',
        mode: 'server',
        retryAfterMs: fail.retryAfterMs,
        failedAttempts: fail.failures,
        message: fail.retryAfterMs
          ? `Код не распознан. Повторная попытка через ${Math.ceil(fail.retryAfterMs / 1000)} с.`
          : 'Код доступа не найден или подпись недействительна.',
      });
      return;
    }

    if (existing?.revoked) {
      const fail = registerFailure(rateKey);
      res.status(403).json({
        state: 'invalid',
        mode: 'server',
        retryAfterMs: fail.retryAfterMs,
        failedAttempts: fail.failures,
        message: 'Этот код доступа был отозван.',
      });
      return;
    }

    if (existing && existing.expiresAt && existing.expiresAt < Date.now()) {
      const fail = registerFailure(rateKey);
      res.status(403).json({
        state: 'invalid',
        mode: 'server',
        retryAfterMs: fail.retryAfterMs,
        failedAttempts: fail.failures,
        message: 'Срок действия этого кода истёк.',
      });
      return;
    }

    const record: StoredActivation = existing ?? {
      codeHash,
      maskedCode: maskCode(code),
      boundDevices: [],
      maxDevices: 1,
      createdAt: Date.now(),
      expiresAt: null,
      source,
    };

    if (!record.boundDevices.includes(deviceId)) {
      if (record.boundDevices.length >= record.maxDevices) {
        registerFailure(rateKey);
        res.status(409).json({
          state: 'bound_elsewhere',
          mode: 'server',
          maskedCode: record.maskedCode,
          maskedDevice: maskDeviceId(record.boundDevices[0]),
          activationCount: record.boundDevices.length,
          maxDevices: record.maxDevices,
          message: `Этот код уже привязан к другому устройству (${maskDeviceId(record.boundDevices[0])}). Лимит активаций: ${record.maxDevices}.`,
        });
        return;
      }
      record.boundDevices.push(deviceId);
    }

    store.activations[codeHash] = record;
    writeStore(store);
    clearFailures(rateKey);

    res.json({
      state: 'pro_active',
      mode: 'server',
      deviceId,
      boundDeviceId: deviceId,
      maskedCode: record.maskedCode,
      expiresAt: record.expiresAt,
      activationCount: record.boundDevices.length,
      maxDevices: record.maxDevices,
      message: 'Pro-доступ активирован на сервере и привязан к этому устройству.',
    });
  });

  app.post('/api/entitlement/deactivate', (req: Request, res: Response) => {
    const deviceId = normalizeDeviceId(req.body?.deviceId);
    if (!DEVICE_ID_REGEX.test(deviceId)) {
      res.status(400).json({state: 'error', message: 'Некорректный device_id.'});
      return;
    }
    const store = readStore();
    let changed = false;
    for (const record of Object.values(store.activations)) {
      const next = record.boundDevices.filter((id) => id !== deviceId);
      if (next.length !== record.boundDevices.length) {
        record.boundDevices = next;
        changed = true;
      }
    }
    if (changed) writeStore(store);
    res.json({
      state: 'free',
      mode: 'server',
      deviceId,
      message: changed
        ? 'Привязка Pro для этого устройства снята.'
        : 'Активная привязка для этого устройства не найдена.',
    });
  });

  app.post('/api/entitlement/dev-issue', (_req: Request, res: Response) => {
    if (!ALLOW_DEV_CODES) {
      res.status(403).json({
        state: 'error',
        message: 'Выпуск тестовых кодов отключён в production-режиме.',
      });
      return;
    }
    const code = issueServerSignedCode();
    const store = readStore();
    const codeHash = sha256(code);
    store.activations[codeHash] = {
      codeHash,
      maskedCode: maskCode(code),
      boundDevices: [],
      maxDevices: 1,
      createdAt: Date.now(),
      expiresAt: Date.now() + 30 * 24 * 60 * 60 * 1000,
      source: 'dev_issue',
    };
    writeStore(store);
    res.json({
      code,
      maskedCode: maskCode(code),
      expiresAt: store.activations[codeHash].expiresAt,
      maxDevices: 1,
    });
  });

  // Fail-closed Bearer authentication helper for bot/admin routes.
  function requireAdminAuth(req: Request, res: Response): boolean {
    if (!ADMIN_TOKEN || ADMIN_TOKEN.length < 16) {
      res.status(503).json({
        ok: false,
        message: 'WEAVENODE_ADMIN_TOKEN не настроен (минимум 16 символов).',
      });
      return false;
    }
    const header = req.headers.authorization || '';
    const match = /^Bearer\s+(.+)$/i.exec(header);
    if (!match || !safeEqual(match[1].trim(), ADMIN_TOKEN)) {
      res.status(401).json({ok: false, message: 'Недействительный токен доступа.'});
      return false;
    }
    return true;
  }

  app.post('/api/entitlement/admin/issue', (req: Request, res: Response) => {
    if (!requireAdminAuth(req, res)) return;
    const ownerId = typeof req.body?.ownerId === 'string' ? req.body.ownerId.trim() : '';
    if (!OWNER_ID_REGEX.test(ownerId)) {
      res.status(400).json({ok: false, message: 'Некорректный ownerId.'});
      return;
    }
    const maxDevicesRaw = Number(req.body?.maxDevices ?? 1);
    const maxDevices = Number.isFinite(maxDevicesRaw)
      ? Math.max(1, Math.min(5, Math.round(maxDevicesRaw)))
      : 1;
    const ttlDaysRaw = req.body?.expiresInDays;
    let expiresAt: number | null = null;
    if (ttlDaysRaw !== null && ttlDaysRaw !== undefined && ttlDaysRaw !== '') {
      const days = Number(ttlDaysRaw);
      if (!Number.isFinite(days) || days < 1 || days > 3650) {
        res.status(400).json({ok: false, message: 'expiresInDays должен быть от 1 до 3650.'});
        return;
      }
      expiresAt = Date.now() + Math.round(days) * 24 * 60 * 60 * 1000;
    } else {
      expiresAt = Date.now() + 30 * 24 * 60 * 60 * 1000;
    }

    const store = readStore();
    const now = Date.now();
    const activeForOwner = Object.values(store.activations).find(
      (entry) =>
        entry.ownerId === ownerId &&
        !entry.revoked &&
        (!entry.expiresAt || entry.expiresAt > now),
    );
    if (activeForOwner) {
      res.json({
        ok: true,
        alreadyIssued: true,
        maskedCode: activeForOwner.maskedCode,
        expiresAt: activeForOwner.expiresAt,
        activationCount: activeForOwner.boundDevices.length,
        maxDevices: activeForOwner.maxDevices,
      });
      return;
    }

    const code = issueServerSignedCode();
    const codeHash = sha256(code);
    store.activations[codeHash] = {
      codeHash,
      maskedCode: maskCode(code),
      boundDevices: [],
      maxDevices,
      createdAt: now,
      expiresAt,
      source: 'bot_issue',
      ownerId,
      revoked: false,
    };
    writeStore(store);

    res.status(201).json({
      ok: true,
      alreadyIssued: false,
      code,
      maskedCode: maskCode(code),
      expiresAt,
      maxDevices,
    });
  });

  app.get('/api/entitlement/admin/lookup', (req: Request, res: Response) => {
    if (!requireAdminAuth(req, res)) return;
    const ownerId = typeof req.query.ownerId === 'string' ? req.query.ownerId.trim() : '';
    if (!OWNER_ID_REGEX.test(ownerId)) {
      res.status(400).json({ok: false, message: 'Некорректный ownerId.'});
      return;
    }
    const store = readStore();
    const now = Date.now();
    const activeForOwner = Object.values(store.activations).find(
      (entry) =>
        entry.ownerId === ownerId &&
        !entry.revoked &&
        (!entry.expiresAt || entry.expiresAt > now),
    );
    if (!activeForOwner) {
      res.json({ok: true, found: false});
      return;
    }
    res.json({
      ok: true,
      found: true,
      maskedCode: activeForOwner.maskedCode,
      expiresAt: activeForOwner.expiresAt,
      activationCount: activeForOwner.boundDevices.length,
      maxDevices: activeForOwner.maxDevices,
    });
  });

  app.post('/api/entitlement/admin/revoke', (req: Request, res: Response) => {
    if (!requireAdminAuth(req, res)) return;
    const ownerId = typeof req.body?.ownerId === 'string' ? req.body.ownerId.trim() : '';
    if (!OWNER_ID_REGEX.test(ownerId)) {
      res.status(400).json({ok: false, message: 'Некорректный ownerId.'});
      return;
    }
    const store = readStore();
    let revokedCount = 0;
    for (const entry of Object.values(store.activations)) {
      if (entry.ownerId === ownerId && !entry.revoked) {
        entry.revoked = true;
        entry.boundDevices = [];
        revokedCount += 1;
      }
    }
    if (revokedCount > 0) writeStore(store);
    res.json({ok: true, revokedCount});
  });

  if (!IS_PROD) {
    const vite = await createViteServer({
      server: {middlewareMode: true},
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(process.cwd(), 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req: Request, res: Response) => {
      res.sendFile(path.resolve(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`WeaveNode Lab server listening on http://0.0.0.0:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
