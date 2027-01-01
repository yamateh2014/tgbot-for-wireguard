"""Private Telegram administration for wg-easy."""
import asyncio
import logging
import os
import re
import secrets
from contextlib import suppress
from datetime import date, datetime
from io import BytesIO

import segno
from dotenv import load_dotenv
from telegram import InlineKeyboardButton as Button, InlineKeyboardMarkup, InputFile, ReplyKeyboardMarkup
from telegram.error import TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

import database as db
from i18n import MENU, MONTHS, action, tr
from panel import Panel, PanelError, servers

PAGE = 5


def keyboard(lang, rows=MENU):
    return ReplyKeyboardMarkup([[tr(lang, k) for k in row] for row in rows], resize_keyboard=True)


def inline(rows):
    return InlineKeyboardMarkup([[Button(label, callback_data=data) for label, data in row] for row in rows])


def size(n):
    if not isinstance(n, (float, int)) or n < 0:
        return '—'
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if n < 1024 or unit == 'TiB':
            return f'{n:.1f} {unit}'
        n /= 1024


def qr_png(config):
    buf = BytesIO()
    segno.make_qr(config, error='L', mode='byte').save(buf, kind='png', scale=5, border=4)
    return buf.getvalue()


async def deliver(msg, lang, name, config, kind):
    if kind in ('create', 'config'):
        filename = re.sub(r'[^\w.-]', '_', name)[:64] + '.conf'
        await msg.reply_document(InputFile(config, filename=filename),
                                 caption=tr(lang, 'file', name=name), protect_content=True)
    if kind in ('create', 'qr'):
        try:
            image = qr_png(config)
        except ValueError:
            await msg.reply_text(tr(lang, 'qr_error'))
            return
        await msg.reply_photo(image, caption=tr(lang, 'photo', name=name), protect_content=True)


def clear(state):
    for k in ('step', 'months', 'day', 'buttons'):
        state.pop(k, None)


def bind(state, verb, *params):
    token = secrets.token_urlsafe(12)
    state.setdefault('buttons', {})[token] = (state['server'], verb, *params)
    return token


async def show_page(msg, state, server, path, lang, page):
    async with Panel(server) as api:
        rows = list((await api.clients()).values())
    if not rows:
        await msg.reply_text(tr(lang, 'empty'), reply_markup=keyboard(lang))
        return
    dates = db.clients(path)
    offset = min(page, (len(rows)-1)//PAGE) * PAGE
    title = tr(lang, 'page', server=server.name, start=offset+1,
               end=min(offset+PAGE, len(rows)), total=len(rows))
    cards = []
    buttons = []
    for pos, row in enumerate(rows[offset:offset+PAGE], offset + 1):
        name = row['name']
        verb = 'disable' if row['enabled'] else 'enable'
        status = tr(lang, 'enabled' if row['enabled'] else 'disabled')
        cards.append(f'{pos}. ' + tr(lang, 'card', name=name[:128], state=status,
                                     day=(dates.get(name) or '—')[:10],
                                     rx=size(row.get('transferRx')), tx=size(row.get('transferTx'))))
        buttons.append([(f"{pos} · {tr(lang, verb)} · {name[:25]}",
                         bind(state, verb, name, row['id'], offset // PAGE))])
    nav = []
    if offset:
        nav.append(('◀', bind(state, 'page', offset//PAGE - 1)))
    if offset + PAGE < len(rows):
        nav.append(('▶', bind(state, 'page', offset//PAGE + 1)))
    if nav:
        buttons.append(nav)
    await msg.reply_text(title + '\n\n' + '\n\n'.join(cards), reply_markup=inline(buttons))


async def handle(update, context):
    msg, user, query = update.effective_message, update.effective_user, update.callback_query
    if not msg or not user or not update.effective_chat or update.effective_chat.type != 'private':
        return
    if query:
        await query.answer()
    cfg = context.bot_data
    if user.id not in cfg['admins']:
        await msg.reply_text(tr('ru' if (user.language_code or '').startswith('ru') else 'en', 'denied'))
        return
    lang = db.language(cfg['folder'], user.id, user.language_code)
    if query and query.data in ('lang:en', 'lang:ru'):
        lang = db.language(cfg['folder'], user.id, choice=query.data[5:])
    try:
        await route(msg, query, context.user_data, cfg, lang)
    except PanelError as e:
        clear(context.user_data)
        await msg.reply_text(tr(lang, str(e)), reply_markup=keyboard(lang))


async def route(msg, query, state, cfg, lang):
    text = '' if query else (msg.text or '').strip()
    cmd = text.split('@')[0].split(' ')[0].lower() if text.startswith('/') else ''
    key = action(text)
    data = (query.data or '') if query else ''
    server = cfg['servers'].get(state.get('server'))

    async def say(k, markup=None, **kw):
        await msg.reply_text(tr(lang, k, **kw), reply_markup=markup)

    async def pick():
        choices = [[(s.name, 'server:' + s.key)] for s in cfg['servers'].values()]
        await say('pick', inline(choices + [[(tr(lang, 'lang'), 'lang')]]))

    async def menu():
        if server:
            await say('menu', keyboard(lang), server=server.name)
        else:
            await pick()

    if cmd in ('/lang', '/language') or key == 'lang' or data == 'lang':
        clear(state)
        return await say('choose', inline([[('English', 'lang:en'), ('Русский', 'lang:ru')]]))
    if data in ('lang:ru', 'lang:en'):
        clear(state)
        return await menu()
    if cmd == '/start' or key == 'server':
        state.clear()
        return await pick()
    if data.startswith('server:'):
        server = cfg['servers'].get(data[7:])
        state.clear()
        if server:
            state['server'] = server.key
        return await menu()
    if not server:
        return await pick()
    path = server.path(cfg['folder'])
    if cmd == '/cancel' or key == 'back':
        clear(state)
        return await menu()
    if cmd:
        return await menu()
    if query:
        item = state.get('buttons', {}).get(data)
        if not item or item[0] != server.key:
            return await say('stale')
        _, verb, *params = item
        clear(state)
        if verb == 'cancel':
            return await menu()
        if verb == 'page':
            return await show_page(msg, state, server, path, lang, params[0])
        name, ident, page = params
        async with Panel(server) as api:
            row = await api.find(name)
            if row['id'] != ident:
                return await say('stale')
            await api.change(row, verb)
            current = (await api.clients()).get(name)
            if verb == 'delete':
                if current is not None:
                    raise PanelError('api')
            elif not current or current['id'] != ident or current['enabled'] != (verb == 'enable'):
                raise PanelError('api')
        if verb == 'delete':
            db.remove(path, name)
            return await say('deleted', keyboard(lang), name=name)
        db.status(path, name, verb == 'enable')
        return await show_page(msg, state, server, path, lang, page)

    back = keyboard(lang, [('back',)])
    if key in ('list', 'create', 'extend', 'delete', 'qr', 'config'):
        clear(state)
        if key == 'list':
            return await show_page(msg, state, server, path, lang, 0)
        if key in ('create', 'extend'):
            state['step'] = key + '_term'
            rows = [tuple(MONTHS)]
            if key == 'create':
                rows.append(('custom',))
            return await say('term', keyboard(lang, rows + [('back',)]))
        state['step'] = key
        return await say('name', back)

    step = state.get('step')
    if not step:
        return await menu()
    if step in ('create_term', 'extend_term'):
        if key == 'custom' and step == 'create_term':
            state['step'] = 'date'
            return await say('date', back)
        months = MONTHS.get(key) or {'1': 1, '6': 6, '12': 12}.get(text)
        if not months:
            return await say('term')
        if step == 'extend_term':
            state.update(step='extend', months=months)
            return await say('name', back)
        state.update(step='create', day=db.add_months(date.today(), months))
        return await say('new', back)
    if step == 'date':
        try:
            day = datetime.strptime(text, '%d.%m.%Y').date()
            if day < date.today():
                raise ValueError
        except ValueError:
            return await say('date', back)
        state.update(step='create', day=day)
        return await say('new', back)

    if not (1 <= len(text) <= 64 and text.isprintable()) or '/' in text or '\\' in text:
        return await say('bad_name', back)
    name = text
    day, months = state.get('day'), state.get('months')
    clear(state)
    if step == 'extend':
        new = db.extend(path, name, months, date.today())
        if not new:
            return await say('no_term', keyboard(lang))
        return await say('extended', keyboard(lang), name=name, day=new)
    async with Panel(server) as api:
        if step == 'create':
            if day < date.today():
                return await say('stale')
            await api.create(name)
            row = await api.find(name)
            db.save(path, name, day)
            await say('created', keyboard(lang), name=name, day=day)
        else:
            row = await api.find(name)
        if step == 'delete':
            buttons = [[(tr(lang, 'confirm'), bind(state, 'delete', name, row['id'], 0)),
                        (tr(lang, 'back'), bind(state, 'cancel'))]]
            return await say('ask', inline(buttons), name=name, server=server.name)
        config = await api.config(row)
    await deliver(msg, lang, name, config, step)
    if step != 'create':
        await menu()


async def notify(app, today):
    cfg = app.bot_data
    for uid in cfg['admins']:
        if not db.has_language(cfg['folder'], uid):
            continue
        lang = db.language(cfg['folder'], uid)
        for server in cfg['servers'].values():
            path = server.path(cfg['folder'])
            for key in list(db.due(path, uid, today)):
                _, name, expiry, days = key
                try:
                    await app.bot.send_message(chat_id=uid, protect_content=True, text=tr(
                        lang, 'remind', name=name, server=server.name, day=expiry[:10], days=days))
                except TelegramError:
                    logging.warning('Reminder delivery failed')
                else:
                    db.sent(path, key)


async def watch(app):
    while True:
        try:
            await notify(app, date.today())
        except Exception as exc:
            logging.error('Reminder check failed: %s', type(exc).__name__)
        await asyncio.sleep(3600)


async def on_start(app):
    if app.bot_data['notify']:
        app.bot_data['task'] = asyncio.create_task(watch(app))


async def on_stop(app):
    task = app.bot_data.pop('task', None)
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


async def error(update, context):
    logging.error('Update failed: %s', type(context.error).__name__)
    if update and update.effective_user and update.effective_message:
        uid = update.effective_user.id
        if uid in context.bot_data['admins'] and update.effective_chat.type == 'private':
            clear(context.user_data)
            lang = db.language(context.bot_data['folder'], uid)
            await update.effective_message.reply_text(tr(lang, 'error'), reply_markup=keyboard(lang))


def build(env):
    admins = {int(x) for x in env.get('ALLOWED_USERS', '').split(',') if x.strip()}
    if not admins or min(admins) < 1 or not env.get('TELEGRAM_TOKEN'):
        raise ValueError('Set TELEGRAM_TOKEN and ALLOWED_USERS')
    folder = env.get('DB_DIR', 'db')
    panels = servers(env)
    for s in panels.values():
        db.init_db(s.path(folder))
    app = (Application.builder().token(env['TELEGRAM_TOKEN'])
           .post_init(on_start).post_shutdown(on_stop).build())
    app.bot_data.update(folder=folder, admins=admins, servers=panels,
                        notify=env.get('REMINDERS', '0') == '1')
    app.add_handler(CommandHandler(['start', 'lang', 'language', 'cancel'], handle, filters.ChatType.PRIVATE))
    app.add_handler(CallbackQueryHandler(handle))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, handle))
    app.add_error_handler(error)
    return app


if __name__ == '__main__':
    os.umask(0o077)
    load_dotenv(interpolate=False)
    logging.basicConfig(level=logging.WARNING)
    build(os.environ).run_polling(allowed_updates=['message', 'callback_query'])
