# Telegram-бот Pro-кодов (WeaveNode Lab · TL-X1)

Бот работает без сторонних npm-пакетов (нужен только Node.js 18+).

> **Важно:** никогда не отправляйте токены в чат и не коммитьте `.env` в GitHub.

## 1. Минимальный режим — только генератор кодов (без сервера и канала)

Нужен только токен от `@BotFather` и ваш числовой Telegram ID (его бот сам подскажет на `/start` или `/myid`):

```bash
# Офлайн-формат WNL0-... (просто для старта):
TELEGRAM_BOT_TOKEN="<токен_от_BotFather>" \
PRO_ADMIN_TG_IDS="<ваш_telegram_id>" \
node bot/boosty-tg-bot.mjs

# Настоящие серверные коды WNL1-... (HMAC, совпадают с server.ts):
TELEGRAM_BOT_TOKEN="<токен_от_BotFather>" \
PRO_ADMIN_TG_IDS="<ваш_telegram_id>" \
WEAVENODE_PRO_SIGNING_SECRET="<секрет_с_сервера>" \
node bot/boosty-tg-bot.mjs
```

Команды в этом режиме:
- `/start`, `/myid` — подсказка и ваш числовой Telegram ID
- `/gen` или `/gen 5` — выдать 1–20 новых Pro-кодов (только для ID из `PRO_ADMIN_TG_IDS`)
- `/check <КОД>` — проверить формат и подпись кода (`WNL1-…` по HMAC или `WNL0-…` / `WN-…` по CRC-16)
- `/pro` — отправить пользователю ссылку на подписку Boosty (`https://boosty.to/weavenode_lab/purchase/4221296?ssource=DIRECT&share=subscription_link`, 20 ₽/мес)

*(Если `PRO_ADMIN_TG_IDS` пустой, команда `/gen` заблокирована для всех и безопасно подскажет ваш ID.)*

## 2. Полный автоматический режим (Boosty → закрытый Telegram-канал)

Как только зададите `BOOSTY_CHANNEL_ID` и `WEAVENODE_ADMIN_TOKEN` (плюс запущенный `server.ts`), бот сам переключится в режим автовыдачи:
- `/pro` проверяет вживую (`getChatMember`), состоит ли человек в закрытом канале Boosty;
- выдаёт ровно 1 уникальный код на `tg:<user_id>` (1 устройство);
- автоматически отзывает код при выходе/исключении из канала (`REVOKE_ON_LEAVE=true`).

```bash
# Сервер
NODE_ENV=production \
WEAVENODE_ALLOW_DEV_CODES=false \
WEAVENODE_PRO_SIGNING_SECRET="<секрет_1>" \
WEAVENODE_ADMIN_TOKEN="<секрет_2>" \
npm run start

# Бот
TELEGRAM_BOT_TOKEN="<токен_от_BotFather>" \
BOOSTY_CHANNEL_ID="-1001234567890" \
WEAVENODE_API_URL="http://127.0.0.1:3000" \
WEAVENODE_ADMIN_TOKEN="<секрет_2>" \
PRO_ADMIN_TG_IDS="<ваш_telegram_id>" \
node bot/boosty-tg-bot.mjs
```
