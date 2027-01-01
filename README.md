# Telegram Bot for wg-easy · 2.0

[English](#english) · [Русский](#russian) · [MIT](LICENSE) · [Changes](CHANGELOG.md)

## English

Manage clients on multiple wg-easy panels in a private Telegram chat. Select a server with
`/start`, switch language with `/language` or `/lang` and abandon an action with `/cancel`.
The first interaction uses Russian for Russian Telegram locales and English otherwise.
Each admin's choice persists across restarts. Selecting a language cancels pending input.

- Create clients and retrieve a protected configuration file or locally generated QR.
- List panel clients five at a time with server RX/TX counters, enable or disable a client.
- Confirm deletion on the selected server. Client names must be unique on each server.
- Store a local date for 1, 6, 12 months or a custom day (DD.MM.YYYY).
  Extending an expired date starts from today. Dates never revoke or renew panel access.
  Optional reminders run hourly for admins who started the bot, 3 days before, 1 day before
  and on the day itself. Dates use the bot's local timezone (UTC in the container).

### Quick start

Use Python 3.12. Copy .env.example to .env and configure it before launching.
Keep credentials private. Every ID in ALLOWED_USERS gets full control of all configured
servers. Use HTTPS with a trusted certificate. VPN profiles contain private keys.
Only use this bot if Telegram cloud delivery of those profiles is acceptable.

```sh
git clone https://github.com/yamateh2014/tgbot-for-wireguard.git
cd tgbot-for-wireguard
cp .env.example .env
chmod 600 .env
# Edit .env before startup
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python bot.py
```

For Docker Compose, prepare a writable ./db directory for container UID 10001, then run
`docker compose up -d --build` instead of starting Python locally. Run one instance per token.

| Setting | Meaning |
| --- | --- |
| TELEGRAM_TOKEN | Bot token from @BotFather |
| ALLOWED_USERS | Comma-separated numeric Telegram IDs |
| DB_DIR | Local SQLite folder, default db. Compose mounts ./db as /app/db |
| SERVER1_KEY | Stable unique database key, 1–32 ASCII letters, digits, hyphens or underscores |
| SERVER1_NAME, SERVER1_URL | Display name and panel base URL without /api |
| SERVER1_VERSION | 14 (default) for legacy session login, 15 for the v15.5.0 Basic API |
| SERVER1_USERNAME | Required in v15 mode. Basic auth cannot use a TOTP-enabled account |
| SERVER1_PASSWORD | Server-specific password, defaults to SESSION_PASSWORD |
| REMINDERS | 1 enables local date reminders, default 0 |

Repeat SERVER1 settings with SERVER2, SERVER3 etc. See [wg-easy API](https://wg-easy.github.io/wg-easy/latest/advanced/api/).
The upstream API is unstable. Test on a staging panel before production.

### Upgrade

Stop the old process and back up .env and the complete database directory.
Keep existing keys and paths. Reinstall dependencies, then run /start to refresh the keyboard.
Cairo is no longer needed. If a request fails, check the panel before retrying.

<a id="russian"></a>

## Русский

Бот управляет клиентами нескольких серверов wg-easy в личном чате.
Команда `/start` открывает выбор сервера, `/language` или `/lang` переключает язык,
`/cancel` отменяет действие. При первом запуске бот использует русский для русской
локали Telegram, в остальных случаях английский. Выбор сохраняется отдельно для
каждого администратора. Переключение языка отменяет текущий ввод.

- Создание клиентов, выдача конфигурации и локальная генерация QR-кода.
- Список из панели по пять записей на страницу, счётчики RX/TX со стороны сервера.
- Включение, отключение и удаление с подтверждением. Имена в пределах сервера должны быть уникальными.
- Локальная дата на 1, 6, 12 месяцев или до выбранного дня (ДД.ММ.ГГГГ).
  Если срок истёк, продление считается с сегодняшнего дня.
  Даты в SQLite не меняют доступ на сервере. Напоминания проверяются раз в час
  и приходят за 3 дня, за день и в саму дату по часовому поясу процесса (в контейнере UTC).

### Установка и обновление

Выполните команды из раздела Quick start с Python 3.12. В файле .env укажите токен
от @BotFather, числовые ID администраторов через запятую и параметры панели.
Все администраторы получают полный доступ ко всем указанным серверам.
Используйте HTTPS с доверенным сертификатом. Конфигурации и QR содержат закрытые ключи
и передаются через облако Telegram. Учитывайте это при выборе способа управления.

Для каждого сервера задайте постоянный ключ SERVER1_KEY, имя SERVER1_NAME, адрес
SERVER1_URL без /api и пароль SERVER1_PASSWORD или общий SESSION_PASSWORD.
Для следующего сервера замените 1 на 2. По умолчанию используется API v14.
Для v15.5.0 укажите SERVER1_VERSION=15 и SERVER1_USERNAME. Basic Auth несовместим
с учётными записями с TOTP. Проверьте совместимость на тестовой панели.
REMINDERS=1 включает уведомления для администраторов, которые уже запускали бота.

Для Docker Compose обеспечьте UID 10001 доступ на запись в ./db и запустите
`docker compose up -d --build`. Не запускайте две копии с одним токеном.
Перед обновлением остановите бота и сохраните резервную копию .env и каталога баз.
Сохраните прежние ключи серверов и пути к базам. Обновите зависимости и нажмите /start.
После ошибки запроса проверьте состояние в панели перед повтором действия.

### Legacy screenshots · Предыдущая версия

| Server · Сервер | Menu · Меню | Clients · Клиенты | Config · Конфигурация |
| --- | --- | --- | --- |
| ![Server](screenshots/01-server-selection.png) | ![Menu](screenshots/02-main-menu.png) | ![Clients](screenshots/03-client-list.png) | ![Config](screenshots/04-config.png) |
