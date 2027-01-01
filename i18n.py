"""Stable action names shared between both Telegram keyboards."""
LABELS = {
    # English, Russian
    'lang': ('🌍 Language', '🌍 Язык'),
    'choose': ('Choose your language / Выберите язык', 'Выберите язык / Choose your language'),
    'server': ('🌐 Switch server', '🌐 Выбрать другой сервер'),
    'pick': ('Select a server', 'Выберите сервер'),
    'menu': ('📍 {server} · Choose an action', '📍 {server} · Выберите действие'),
    'denied': ('Access denied.', 'Нет доступа.'),
    'back': ('⬅️ Back', '⬅️ Назад'),
    'cancel': ('Cancelled.', 'Отменено.'),
    'config': ('📄 Download config', '📄 Скачать конфиг'),
    'qr': ('📲 Show QR code', '📲 Запросить QR'),
    'create': ('➕ Create client', '➕ Создать клиента'),
    'delete': ('🗑 Delete client', '🗑 Удалить клиента'),
    'extend': ('⏳ Extend term', '⏳ Продлить срок действия'),
    'list': ('👥 Clients', '👥 Список клиентов'),
    'name': ('Enter the client name.', 'Введите имя клиента.'),
    'new': ('Enter a new client name.', 'Введите имя нового клиента.'),
    'bad_name': ('Use 1–64 printable characters without slashes.', 'Введите от 1 до 64 печатных символов без слешей.'),
    'term': ('Choose a reminder period. Access will not be disabled automatically.',
             'Выберите срок для напоминаний. Доступ автоматически не отключается.'),
    'one': ('1 month', '1 мес'),
    'six': ('6 months', '6 мес'),
    'year': ('12 months', '12 мес'),
    'custom': ('🗓 Pick a date', '🗓 Указать дату'),
    'date': ('Enter today or a future date as DD.MM.YYYY.', 'Введите сегодняшнюю или будущую дату в формате ДД.ММ.ГГГГ.'),
    'created': ('✅ {name} created. Reminder date: {day}', '✅ Клиент {name} создан. Дата напоминания: {day}'),
    'extended': ('✅ {name} · New local date: {day}', '✅ {name} · Новая дата в базе бота: {day}'),
    'no_term': ('No local date for this client.', 'В базе бота нет даты для этого клиента.'),
    'ask': ('Delete {name} from {server}? This cannot be undone.',
            'Удалить {name} с сервера {server}? Действие необратимо.'),
    'confirm': ('Delete permanently', 'Удалить навсегда'),
    'deleted': ('Deleted {name}.', 'Клиент {name} удалён.'),
    'enable': ('▶ Enable', '▶ Включить'),
    'disable': ('⏸ Disable', '⏸ Отключить'),
    'enabled': ('🟢 Enabled', '🟢 Включён'),
    'disabled': ('🔴 Disabled', '🔴 Отключён'),
    'empty': ('No clients on this server.', 'На этом сервере нет клиентов.'),
    'card': ('{name} · {state}\nLocal date: {day}\nTraffic (server) · RX {rx} / TX {tx}',
             '{name} · {state}\nДата в боте: {day}\nТрафик сервера · RX {rx} / TX {tx}'),
    'page': ('{server} · Clients {start}–{end} of {total}', '{server} · Клиенты {start}–{end} из {total}'),
    'file': ('Configuration for {name}', 'Конфигурация для {name}'),
    'photo': ('QR code for {name}', 'QR-код для {name}'),
    'remind': ('⏳ {server} · {name}\nReminder date: {day} · Days left: {days}',
               '⏳ {server} · {name}\nДата напоминания: {day} · Осталось дней: {days}'),
    'auth': ('Sign-in failed. Check the panel credentials and API version.',
             'Не удалось войти. Проверьте данные для входа и версию API.'),
    'api': ('No reliable response from wg-easy. Check the panel before retrying.',
            'Нет подтверждения от wg-easy. Перед повтором проверьте состояние в панели.'),
    'duplicate': ('That name already exists. Choose another.', 'Это имя уже занято. Выберите другое.'),
    'ambiguous': ('Duplicate names on this server. Resolve them in the panel.',
                  'На сервере есть одинаковые имена. Переименуйте клиентов в панели.'),
    'missing': ('Client not found on this server.', 'Клиент не найден на этом сервере.'),
    'config_error': ('Configuration unavailable.', 'Не удалось получить конфигурацию.'),
    'qr_error': ('QR unavailable. Download the configuration file.', 'QR-код недоступен. Скачайте конфигурацию.'),
    'stale': ('This menu has expired. Use /start.', 'Меню устарело. Нажмите /start.'),
    'error': ('Operation interrupted. Check the panel and local data before retrying.',
              'Операция прервана. Перед повтором проверьте панель и локальные данные.'),
}

MENU = (('config', 'qr'), ('create', 'delete'), ('extend', 'list'), ('server', 'lang'))
MONTHS = {'one': 1, 'six': 6, 'year': 12}


def tr(lang, key, **values):
    return LABELS[key][int(lang == 'ru')].format(**values)


def action(text):
    return next((key for key, labels in LABELS.items() if text in labels), None)
