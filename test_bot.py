import json
import tempfile
import unittest
from datetime import date, timedelta
from string import Formatter
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import httpx
from telegram.error import TelegramError

import bot
import database as db
from i18n import LABELS, tr, action, MENU
from panel import Server, Panel, PanelError, servers


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.s = Server('de', 'DE', 'https://test.invalid', 'fake')
        self.path = self.s.path(self.folder)
        db.init_db(self.path)
        self.cfg = dict(admins={42, 43}, folder=self.folder, servers={'de': self.s})
        self.ctx = NS(user_data={'server': 'de'}, bot_data=self.cfg)
        self.msg = AsyncMock()
        self.user = NS(id=42, language_code='en')
        self.rows = [dict(id='abc', name='Phone', enabled=True, transferRx=2048)]
        self.calls = []
        self.failure = None
        self.transport = httpx.MockTransport(self.respond)
        p = patch.object(bot, 'Panel', lambda s: Panel(s, self.transport))
        p.start()
        self.addCleanup(p.stop)

    def respond(self, req):
        self.calls.append(req)
        path = req.url.path
        if path == '/api/session':
            return httpx.Response(200, headers={'Set-Cookie': 'sid=dummy; Path=/'}, json={})
        if path.startswith('/api/wireguard'):
            self.assertIn('sid=dummy', req.headers['cookie'])
        else:
            self.assertTrue(req.headers['authorization'].startswith('Basic '))
        if self.failure == req.method:
            return httpx.Response(503)
        if path.endswith('/configuration'):
            return httpx.Response(200, content=b'[Interface]\n# fake\n[Peer]')
        if req.method == 'GET':
            return httpx.Response(200, json=self.rows)
        if req.method == 'DELETE':
            self.rows.clear()
        elif path.endswith('able'):
            self.rows[0]['enabled'] = path.endswith('/enable')
        else:
            self.rows.append(dict(id=9, name=json.loads(req.content)['name'], enabled=True))
        return httpx.Response(200, json={'success': True})

    async def send(self, text='', data=None):
        self.msg.reset_mock()
        self.msg.text = text
        query = NS(data=data, answer=AsyncMock()) if data else None
        await bot.handle(NS(effective_message=self.msg, effective_user=self.user,
                            effective_chat=NS(type='private'), callback_query=query), self.ctx)
        if self.msg.reply_text.called:
            return self.msg.reply_text.call_args.args[0]

    def button(self, row=0):
        return self.msg.reply_text.call_args.kwargs['reply_markup'].inline_keyboard[row][0].callback_data

    def test_translations(self):
        for en, ru in LABELS.values():
            fields = lambda x: sorted(f for _, f, _, _ in Formatter().parse(x) if f)
            self.assertEqual(fields(en), fields(ru))
        for lang in ['en', 'ru']:
            for row in MENU:
                for k in row:
                    self.assertEqual(action(tr(lang, k)), k)

    async def test_language_persists(self):
        self.user.language_code = 'ru-RU'
        self.assertIn('Выберите', await self.send('/start'))
        await self.send('/language')
        self.assertIn('Select', await self.send(data='lang:en'))
        self.ctx.user_data = {}
        self.assertIn('Select', await self.send('/start'))
        self.assertIn('Choose', await self.send(data='server:de'))
        self.user.id = 43
        self.assertIn('Выберите', await self.send('/start'))

    async def test_ru_flow(self):
        self.user.language_code = 'ru'
        await self.send(tr('ru', 'create'))
        self.assertIn('имя', await self.send('6 мес'))
        self.assertIn('создан', await self.send('Планшет'))
        self.assertIn('Планшет', db.clients(self.path))
        self.msg.reply_document.assert_awaited_once()
        self.msg.reply_photo.assert_awaited_once()
        self.assertIn('Включён', await self.send(tr('ru', 'list')))

    async def test_wrong_date_then_cancel(self):
        await self.send(tr('en', 'create'))
        await self.send(tr('en', 'custom'))
        for value in ('31.02.2035', '01.01.2000'):
            self.assertIn('DD.MM', await self.send(value))
        await self.send('01.02.2099')
        await self.send('/cancel')
        await self.send('Phone')
        self.assertFalse(self.calls)

    async def test_reject_unauthorized(self):
        self.user.id = 99
        self.assertIn('denied', await self.send(data='server:de'))
        self.assertFalse(self.calls)
        self.assertFalse(db.has_language(self.folder, 99))

    async def test_duplicate(self):
        await self.send(tr('en', 'create'))
        await self.send('1 month')
        self.assertIn('already', await self.send('Phone'))
        self.assertEqual(db.clients(self.path), {})

    async def test_failed_creation(self):
        self.failure = 'POST'
        await self.send(tr('en', 'create'))
        await self.send('6 months')
        self.assertIn('retry', await self.send('Laptop'))
        self.assertFalse(db.clients(self.path))

    async def test_failed_list_preserves_record(self):
        db.save(self.path, 'Phone', date.today())
        self.failure = 'GET'
        await self.send(tr('en', 'delete'))
        self.assertIn('retry', await self.send('Phone'))
        self.assertIn('Phone', db.clients(self.path))
        self.assertFalse(any(c.method == 'DELETE' for c in self.calls))

    async def test_delete_requires_confirmation(self):
        db.save(self.path, 'Phone', date.today())
        await self.send(tr('en', 'delete'))
        await self.send('Phone')
        btn = self.button()
        self.assertEqual(len(self.rows), 1)
        self.assertIn('Deleted', await self.send(data=btn))
        self.assertFalse(db.clients(self.path))
        self.assertIn('expired', await self.send(data=btn))

    async def test_replaced_client(self):
        await self.send(tr('en', 'delete'))
        await self.send('Phone')
        btn = self.button()
        self.rows[0]['id'] = 'another'
        self.assertIn('expired', await self.send(data=btn))
        self.assertTrue(self.rows)

    async def test_toggle_traffic(self):
        self.assertIn('2.0 KiB', await self.send(tr('en', 'list')))
        self.assertIn('Disabled', await self.send(data=self.button()))
        self.assertIn('Enabled', await self.send(data=self.button()))

    async def test_pages(self):
        self.rows.extend(dict(name='user'+str(i), id=i, enabled=True) for i in range(10))
        self.assertIn('1–5', await self.send(tr('en', 'list')))
        self.assertIn('6–10', await self.send(data=self.button(-1)))

    async def test_stale_after_switch(self):
        await self.send(tr('en', 'list'))
        btn = self.button()
        self.cfg['servers']['fr'] = Server('fr', 'FR', 'https://other.invalid', 'x')
        await self.send(data='server:fr')
        self.assertIn('expired', await self.send(data=btn))
        self.assertTrue(self.rows[0]['enabled'])

    async def test_15(self):
        s = Server('uk', 'UK', 'https://test.invalid', 'fake', '15', 'demo')
        async with Panel(s, self.transport) as api:
            await api.create('Tablet')
            self.assertEqual(self.calls[-1].url.path, '/api/client')
            self.assertEqual(json.loads(self.calls[-1].content), dict(name='Tablet', expiresAt=None))
            config = await api.config(await api.find('Tablet'))
            self.assertTrue(bot.qr_png(config).startswith(b'\x89PNG'))
            self.assertEqual(self.calls[-1].url.path, '/api/client/9/configuration')

    async def test_ambiguous(self):
        self.rows.append(dict(self.rows[0], id=99))
        async with Panel(self.s, self.transport) as api:
            with self.assertRaisesRegex(PanelError, 'ambiguous'):
                await api.find('Phone')

    def test_legacy_db(self):
        with db.db(self.path) as c:
            c.execute("INSERT INTO clients(name,status,expiry_date) VALUES ('old','disabled','2024-01-31T23:59:59')")
        db.init_db(self.path)
        self.assertEqual(db.extend(self.path, 'old', 1, date(2024, 1, 1)), date(2024, 2, 29))
        self.assertEqual(db.extend(self.path, 'old', 1, date(2027, 1, 31)), date(2027, 2, 28))

    async def test_reminders(self):
        today = date.today()
        db.save(self.path, 'Phone', today + timedelta(days=3))
        db.language(self.folder, 42, choice='ru')
        app = NS(bot_data=self.cfg, bot=AsyncMock())
        app.bot.send_message.side_effect = [TelegramError('offline'), None, None]
        for _ in range(3):
            await bot.notify(app, today)
        self.assertEqual(app.bot.send_message.await_count, 2)
        self.assertIn('Осталось дней: 3', app.bot.send_message.call_args.kwargs['text'])
        await bot.notify(app, today + timedelta(days=2))
        self.assertEqual(app.bot.send_message.await_count, 3)

    def test_build(self):
        env = dict(TELEGRAM_TOKEN='123:fake', ALLOWED_USERS='42', DB_DIR=self.folder,
                   SESSION_PASSWORD='fake', SERVER1_KEY='de', SERVER1_NAME='DE',
                   SERVER1_URL='https://test.invalid')
        self.assertEqual(bot.build(env).bot_data['admins'], {42})
        with self.assertRaises(ValueError):
            servers(dict(env, SERVER1_KEY='../unsafe'))
        with self.assertRaises(ValueError):
            servers(dict(env, SERVER1_VERSION='15'))
