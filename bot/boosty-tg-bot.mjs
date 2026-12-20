#!/usr/bin/env node
/**
 * WeaveNode Lab — Telegram bot for TL-X1 Pro codes.
 * Zero external dependencies (Node.js 18+). Never prints tokens or issued codes.
 *
 * Modes:
 * 1. Minimal generator mode (only TELEGRAM_BOT_TOKEN + PRO_ADMIN_TG_IDS required):
 *    - /start or /myid -> shows commands and your numeric Telegram ID
 *    - /gen [1..20]    -> owner-only Pro code generator:
 *                         * WNL1-XXXX-XXXX-XXXXXXXX (HMAC-SHA256) if WEAVENODE_PRO_SIGNING_SECRET is set
 *                         * WNL0-XXXX-XXXX-CCCC (offline CRC-16) otherwise
 *    - /pro            -> sends Boosty instructions (until BOOSTY_CHANNEL_ID is configured)
 *
 * 2. Full Boosty auto-mode (when BOOSTY_CHANNEL_ID and WEAVENODE_ADMIN_TOKEN are set):
 *    - /pro            -> checks live channel membership via getChatMember and issues 1 code per user
 *    - /status         -> shows masked code status
 *    - chat_member     -> revokes code automatically when user leaves (REVOKE_ON_LEAVE=true)
 */

import crypto from 'node:crypto';

const TELEGRAM_BOT_TOKEN = (process.env.TELEGRAM_BOT_TOKEN || '').trim();
const PRO_SIGNING_SECRET = (process.env.WEAVENODE_PRO_SIGNING_SECRET || '').trim();
const PRO_ADMIN_TG_IDS = new Set(
  (process.env.PRO_ADMIN_TG_IDS || '')
    .split(',')
    .map((s) => s.trim())
    .filter((s) => /^\d+$/.test(s)),
);

const BOOSTY_CHANNEL_ID = (process.env.BOOSTY_CHANNEL_ID || '').trim();
const WEAVENODE_API_URL = (process.env.WEAVENODE_API_URL || 'http://127.0.0.1:3000').replace(/\/+$/, '');
const WEAVENODE_ADMIN_TOKEN = (process.env.WEAVENODE_ADMIN_TOKEN || '').trim();
const BOOSTY_URL = (process.env.BOOSTY_URL || 'https://boosty.to/weavenode_lab/purchase/4221296?ssource=DIRECT&share=subscription_link').trim();
const PRO_CODE_TTL_DAYS = Number(process.env.PRO_CODE_TTL_DAYS || 30);
const REVOKE_ON_LEAVE = (process.env.REVOKE_ON_LEAVE || 'true').toLowerCase() !== 'false';

if (!TELEGRAM_BOT_TOKEN) {
  console.error('Ошибка запуска: задайте TELEGRAM_BOT_TOKEN в окружении (.env).');
  process.exit(1);
}

const AUTO_BOOSTY_MODE = Boolean(BOOSTY_CHANNEL_ID && WEAVENODE_ADMIN_TOKEN);
const TG_API = `https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}`;
const ACTIVE_MEMBER_STATUSES = new Set(['creator', 'administrator', 'member', 'restricted']);
const CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

function pickChars(len) {
  const bytes = crypto.randomBytes(len);
  let out = '';
  for (let i = 0; i < len; i += 1) {
    out += CODE_ALPHABET[bytes[i] % CODE_ALPHABET.length];
  }
  return out;
}

function computeOfflineChecksum(body) {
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

function generateProCode() {
  if (PRO_SIGNING_SECRET) {
    const body = `WNL1-${pickChars(4)}-${pickChars(4)}`;
    const sig = crypto
      .createHmac('sha256', PRO_SIGNING_SECRET)
      .update(body)
      .digest('hex')
      .slice(0, 8)
      .toUpperCase();
    return {code: `${body}-${sig}`, kind: 'server'};
  }
  const body = `WNL0-${pickChars(4)}-${pickChars(4)}`;
  return {code: `${body}-${computeOfflineChecksum(body)}`, kind: 'offline'};
}

function verifyCodeFormat(raw) {
  const code = String(raw || '')
    .trim()
    .toUpperCase()
    .replace(/[\u2010-\u2015\u2212]/g, '-')
    .replace(/\s+/g, '');
  const parts = code.split('-');
  if (parts.length !== 4) return {valid: false, kind: 'unknown', reason: 'Неверный формат кода (нужны 4 блока через дефис).'};
  const [prefix, p1, p2, check] = parts;
  if (!/^[A-Z0-9]{4}$/.test(p1) || !/^[A-Z0-9]{4}$/.test(p2)) {
    return {valid: false, kind: 'unknown', reason: 'Неверные символы в коде.'};
  }
  const body = `${prefix}-${p1}-${p2}`;
  if (prefix === 'WNL1') {
    if (!PRO_SIGNING_SECRET) {
      return {valid: false, kind: 'server', reason: 'WEAVENODE_PRO_SIGNING_SECRET не задан — проверка HMAC недоступна.'};
    }
    if (!/^[0-9A-F]{8}$/.test(check)) {
      return {valid: false, kind: 'server', reason: 'Неверная длина подписи WNL1.'};
    }
    const expected = crypto
      .createHmac('sha256', PRO_SIGNING_SECRET)
      .update(body)
      .digest('hex')
      .slice(0, 8)
      .toUpperCase();
    const ok = crypto.timingSafeEqual(Buffer.from(check), Buffer.from(expected));
    return ok
      ? {valid: true, kind: 'server', reason: 'Подпись HMAC-SHA256 корректна (WNL1).'}
      : {valid: false, kind: 'server', reason: 'Подпись HMAC-SHA256 не совпадает.'};
  }
  if (prefix === 'WNL0' || prefix === 'WN') {
    if (!/^[0-9A-F]{4}$/.test(check)) {
      return {valid: false, kind: 'offline', reason: 'Неверная длина контрольной суммы.'};
    }
    const ok = check === computeOfflineChecksum(body);
    return ok
      ? {valid: true, kind: 'offline', reason: `Контрольная сумма CRC-16 корректна (${prefix}).`}
      : {valid: false, kind: 'offline', reason: 'Контрольная сумма CRC-16 не совпадает.'};
  }
  return {valid: false, kind: 'unknown', reason: 'Неизвестный префикс кода.'};
}

async function handleCheckCommand(chatId, rawCode) {
  if (!rawCode.trim()) {
    await sendMessage(chatId, 'Использование: /check WNL1-XXXX-XXXX-XXXXXXXX (или WNL0-... / WN-...)');
    return;
  }
  const res = verifyCodeFormat(rawCode);
  await sendMessage(
    chatId,
    `${res.valid ? 'Код действителен' : 'Код не прошёл проверку'}\n` +
      `Тип: ${res.kind === 'server' ? 'серверный (WNL1)' : res.kind === 'offline' ? 'офлайн/CRC-16' : 'неизвестный'}\n` +
      `${res.reason}`,
  );
}

async function tgCall(method, payload) {
  const res = await fetch(`${TG_API}/${method}`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(`Telegram ${method} failed (${res.status})`);
  }
  return data.result;
}

async function sendMessage(chatId, text) {
  return tgCall('sendMessage', {
    chat_id: chatId,
    text,
    disable_web_page_preview: true,
  });
}

async function adminCall(path, method = 'POST', body = undefined) {
  const res = await fetch(`${WEAVENODE_API_URL}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${WEAVENODE_ADMIN_TOKEN}`,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.message || `Server API error (${res.status})`);
  }
  return data;
}

async function isActiveChannelMember(userId) {
  try {
    const member = await tgCall('getChatMember', {
      chat_id: BOOSTY_CHANNEL_ID,
      user_id: userId,
    });
    if (!member) return false;
    if (member.status === 'restricted') return Boolean(member.is_member);
    return ACTIVE_MEMBER_STATUSES.has(member.status);
  } catch {
    return false;
  }
}

async function handleGenCommand(chatId, userId, rawArg) {
  if (PRO_ADMIN_TG_IDS.size === 0) {
    await sendMessage(
      chatId,
      `Генерация пока заблокирована (не задан PRO_ADMIN_TG_IDS).\n` +
        `Ваш Telegram ID: ${userId}\n\n` +
        `Добавьте его в окружение при запуске:\nPRO_ADMIN_TG_IDS=${userId}`,
    );
    return;
  }

  if (!PRO_ADMIN_TG_IDS.has(String(userId))) {
    await sendMessage(chatId, 'Команда /gen доступна только владельцу бота.');
    return;
  }

  const parsed = Number.parseInt((rawArg || '1').trim(), 10);
  const count = Number.isFinite(parsed) ? Math.max(1, Math.min(20, parsed)) : 1;

  const items = Array.from({length: count}, () => generateProCode());
  const isServer = items[0].kind === 'server';
  const lines = items.map((item, idx) => `${idx + 1}. ${item.code}`).join('\n');

  const note = isServer
    ? 'Формат: серверный HMAC-код (WNL1). Подходит для server.ts с тем же WEAVENODE_PRO_SIGNING_SECRET.'
    : 'Формат: офлайн-код (WNL0, CRC-16). Для настоящей серверной защиты задайте WEAVENODE_PRO_SIGNING_SECRET.';

  await sendMessage(
    chatId,
    `Сгенерировано кодов: ${count}\n\n${lines}\n\n${note}`,
  );
}

async function handleProCommand(chatId, userId) {
  if (!AUTO_BOOSTY_MODE) {
    await sendMessage(
      chatId,
      `Автоматическая проверка подписки пока не включена.\n\n` +
        `1. Оформите подписку (20 ₽/мес) на ${BOOSTY_URL}\n` +
        `2. После оплаты напишите разработчику — он выдаст ваш персональный Pro-код.\n` +
        `3. Вставьте код в приложении в разделе «Pro / Boosty» (не забудьте вписать код из буфера обмена).`,
    );
    return;
  }

  const isMember = await isActiveChannelMember(userId);
  if (!isMember) {
    await sendMessage(
      chatId,
      `Подписка не найдена.\n\n` +
        `1. Оформите подписку (20 ₽/мес) на ${BOOSTY_URL}\n` +
        `2. Привяжите ваш Telegram в настройках Boosty — официальный бот сам добавит вас в закрытый канал.\n` +
        `3. После этого снова отправьте команду /pro.`,
    );
    return;
  }

  const ownerId = `tg:${userId}`;
  const result = await adminCall('/api/entitlement/admin/issue', 'POST', {
    ownerId,
    maxDevices: 1,
    expiresInDays: Number.isFinite(PRO_CODE_TTL_DAYS) && PRO_CODE_TTL_DAYS >= 1 ? PRO_CODE_TTL_DAYS : 30,
  });

  const expiresText = result.expiresAt
    ? new Date(result.expiresAt).toLocaleDateString('ru-RU')
    : 'бессрочно';

  if (result.alreadyIssued) {
    await sendMessage(
      chatId,
      `Для вашего Telegram-аккаунта уже выдан активный Pro-код: ${result.maskedCode}\n` +
        `Действует до: ${expiresText}\n` +
        `Активаций: ${result.activationCount}/${result.maxDevices}\n\n` +
        `Повторная выдача второго кода на тот же аккаунт отключена.`,
    );
    return;
  }

  await sendMessage(
    chatId,
    `Ваш персональный Pro-код (WeaveNode Lab · TL-X1):\n\n` +
      `${result.code}\n\n` +
      `• Лимит: 1 устройство (device_id)\n` +
      `• Действует до: ${expiresText}\n\n` +
      `Вставьте этот код в приложении в разделе «Pro / Boosty».`,
  );
}

async function handleStatusCommand(chatId, userId) {
  if (!AUTO_BOOSTY_MODE) {
    await sendMessage(chatId, `Ваш Telegram ID: ${userId}\nРежим бота: минимальный генератор кодов.`);
    return;
  }
  const ownerId = `tg:${userId}`;
  const result = await adminCall(`/api/entitlement/admin/lookup?ownerId=${encodeURIComponent(ownerId)}`, 'GET');
  if (!result.found) {
    await sendMessage(chatId, 'Активного Pro-кода для этого Telegram-аккаунта пока нет. Отправьте /pro.');
    return;
  }
  const expiresText = result.expiresAt
    ? new Date(result.expiresAt).toLocaleDateString('ru-RU')
    : 'бессрочно';
  await sendMessage(
    chatId,
    `Статус Pro-кода: активен\n` +
      `Код: ${result.maskedCode}\n` +
      `Активаций: ${result.activationCount}/${result.maxDevices}\n` +
      `Действует до: ${expiresText}`,
  );
}

async function handleMessage(msg) {
  if (!msg || !msg.from || msg.from.is_bot) return;
  if (msg.chat?.type !== 'private') return;
  const text = (msg.text || '').trim();
  const chatId = msg.chat.id;
  const userId = msg.from.id;

  if (text.startsWith('/start')) {
    const isAdmin = PRO_ADMIN_TG_IDS.has(String(userId));
    await sendMessage(
      chatId,
      `WeaveNode Lab · Бот Pro-кодов TL-X1 (20 ₽/мес)\n` +
        `Режим: ${AUTO_BOOSTY_MODE ? 'автовыдача через канал Boosty' : 'минимальный генератор и проверка кодов'}\n\n` +
        `Команды:\n` +
        `/pro — получить Pro-код (или инструкцию Boosty)\n` +
        `/check КОД — проверить формат и подпись кода\n` +
        `/status — статус подписки и кода\n` +
        `/myid — ваш Telegram ID (${userId})` +
        (isAdmin || PRO_ADMIN_TG_IDS.size === 0 ? `\n/gen [1..20] — сгенерировать коды (только владелец)` : '') +
        `\n\nПодписка Boosty (20 ₽/мес): ${BOOSTY_URL}`,
    );
    return;
  }

  if (text.startsWith('/myid')) {
    await sendMessage(chatId, `Ваш Telegram ID: ${userId}`);
    return;
  }

  if (text.startsWith('/check')) {
    const arg = text.split(/\s+/).slice(1).join(' ');
    await handleCheckCommand(chatId, arg);
    return;
  }

  if (text.startsWith('/gen') || text.startsWith('/new')) {
    const arg = text.split(/\s+/).slice(1).join(' ');
    await handleGenCommand(chatId, userId, arg);
    return;
  }

  if (text.startsWith('/pro')) {
    await handleProCommand(chatId, userId);
    return;
  }

  if (text.startsWith('/status')) {
    await handleStatusCommand(chatId, userId);
    return;
  }

  await sendMessage(chatId, 'Доступные команды: /start, /pro, /check КОД, /status, /myid' + (PRO_ADMIN_TG_IDS.has(String(userId)) ? ', /gen [число]' : ''));
}

async function handleChatMemberUpdate(update) {
  if (!AUTO_BOOSTY_MODE || !REVOKE_ON_LEAVE) return;
  if (!update || String(update.chat?.id) !== String(BOOSTY_CHANNEL_ID)) return;
  const userId = update.new_chat_member?.user?.id;
  const newStatus = update.new_chat_member?.status;
  if (!userId) return;
  if (newStatus === 'left' || newStatus === 'kicked') {
    await adminCall('/api/entitlement/admin/revoke', 'POST', {ownerId: `tg:${userId}`});
  }
}

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function main() {
  console.log(
    `WeaveNode Lab Telegram bot started (mode=${AUTO_BOOSTY_MODE ? 'boosty_auto' : 'minimal_generator'}, codeFormat=${PRO_SIGNING_SECRET ? 'WNL1_HMAC' : 'WNL0_OFFLINE'}).`,
  );
  let offset = 0;

  while (true) {
    try {
      const allowed = AUTO_BOOSTY_MODE ? ['message', 'chat_member'] : ['message'];
      const updates = await tgCall('getUpdates', {
        offset,
        timeout: 25,
        allowed_updates: allowed,
      });
      for (const upd of updates) {
        offset = upd.update_id + 1;
        try {
          if (upd.message) {
            await handleMessage(upd.message);
          } else if (upd.chat_member) {
            await handleChatMemberUpdate(upd.chat_member);
          }
        } catch (err) {
          console.error('Update handling error:', err instanceof Error ? err.message : 'unknown');
        }
      }
    } catch (err) {
      console.error('Polling error:', err instanceof Error ? err.message : 'unknown');
      await sleep(3000);
    }
  }
}

main().catch((err) => {
  console.error('Fatal bot error:', err instanceof Error ? err.message : 'unknown');
  process.exit(1);
});
