"""wg-easy API adapters. No retries for mutations, no redirects with credentials."""
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import httpx


class PanelError(Exception):
    """The exception value is a translation key, never the upstream response."""


@dataclass(frozen=True)
class Server:
    key: str
    name: str
    url: str
    password: str = field(repr=False)
    version: str = '14'
    username: str = ''

    def path(self, folder):
        return Path(folder) / (self.key + '.db')


def servers(env):
    result = {}
    for prefix in sorted({k.split('_')[0] for k in env if re.fullmatch(r'SERVER[1-9]\d*_KEY', k)}):
        def read(k, default=''):
            return env.get(prefix + '_' + k, default)
        s = Server(read('KEY'), read('NAME'), read('URL').rstrip('/'),
                   read('PASSWORD') or env.get('SESSION_PASSWORD'), read('VERSION', '14'),
                   read('USERNAME'))
        url = urlsplit(s.url)
        if (not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', s.key) or s.key in result
                or not s.name or not s.password or s.version not in ('14', '15')
                or url.scheme not in ('http', 'https') or not url.hostname
                or url.username or url.query or url.fragment or (s.version == '15' and not s.username)):
            raise ValueError(f'Check {prefix} settings and password')
        result[s.key] = s
    if not result:
        raise ValueError('Set SERVER1_KEY, SERVER1_URL and SERVER1_NAME')
    return result


class Panel:
    def __init__(self, server, transport=None):
        self.server = server
        self.v15 = server.version == '15'
        self.root = '/api/client' if self.v15 else '/api/wireguard/client'
        self.transport = transport

    async def __aenter__(self):
        s = self.server
        self.http = httpx.AsyncClient(base_url=s.url, timeout=15, transport=self.transport,
                                      auth=(s.username, s.password) if self.v15 else None)
        try:
            if not self.v15:
                await self.call('POST', '/api/session', json={'password': s.password})
                if not self.http.cookies:
                    raise PanelError('auth')
        except BaseException:
            await self.http.aclose()
            raise
        return self

    async def __aexit__(self, *exc):
        await self.http.aclose()

    async def call(self, method, path, **kwargs):
        try:
            response = await self.http.request(method, path, **kwargs)
            if response.status_code in (401, 403):
                raise PanelError('auth')
            if response.status_code == 409:
                raise PanelError('duplicate')
            response.raise_for_status()
            if 'text/html' in response.headers.get('content-type', ''):
                raise PanelError('api')
            return response
        except httpx.HTTPError:
            raise PanelError('api') from None

    async def clients(self):
        try:
            rows = (await self.call('GET', self.root)).json()
            if not isinstance(rows, list):
                raise PanelError('api')
            result = {}
            for row in rows:
                name = row['name']
                if (not isinstance(name, str) or not name or not isinstance(row['enabled'], bool)
                        or not re.fullmatch(r'[0-9a-zA-Z_-]+', str(row['id'])) or row['id'] is None):
                    raise PanelError('api')
                if name in result:
                    raise PanelError('ambiguous')
                result[name] = row
            return result
        except (ValueError, KeyError, TypeError):
            raise PanelError('api') from None

    async def find(self, name):
        row = (await self.clients()).get(name)
        if not row:
            raise PanelError('missing')
        return row

    async def mutate(self, method, path, **kwargs):
        response = await self.call(method, path, **kwargs)
        if self.v15 or response.content.strip():
            try:
                body = response.json()
                if not isinstance(body, dict) or body.get('success', not self.v15) is not True or body.get('error'):
                    raise PanelError('api')
            except ValueError:
                raise PanelError('api') from None

    async def create(self, name):
        if name in await self.clients():
            raise PanelError('duplicate')
        data = {'name': name}
        if self.v15:
            data['expiresAt'] = None  # Local reminder date, just like v14.
        await self.mutate('POST', self.root, json=data)

    async def change(self, row, action):
        path = self.root + '/' + str(row['id'])
        if action == 'delete':
            await self.mutate('DELETE', path)
        elif action in ('enable', 'disable'):
            await self.mutate('POST', path + '/' + action)
        else:
            raise ValueError('Unknown action')

    async def config(self, row):
        path = self.root + '/' + str(row['id']) + '/configuration'
        data = (await self.call('GET', path)).content
        if b'[Interface]' not in data or b'[Peer]' not in data:
            raise PanelError('config_error')
        return data
