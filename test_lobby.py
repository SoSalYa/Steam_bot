import re, json, html, time, asyncio, os
from typing import Dict, List
from flask import Flask, Response, abort
import types, sys
try:
    import aiohttp
except ImportError:
    aiohttp = types.ModuleType('aiohttp')
    class ClientError(Exception): pass
    class ClientTimeout:
        def __init__(self, total=None): self.total = total
    aiohttp.ClientError, aiohttp.ClientTimeout = ClientError, ClientTimeout
    sys.modules['aiohttp'] = aiohttp

src = open('bot.py', encoding='utf-8').read()
def grab(start, end):
    i = src.index(start); return src[i:src.index(end, i)]

os.environ['PUBLIC_BASE_URL'] = 'https://bot.example.com/'
ns = dict(re=re, json=json, html=html, time=time, asyncio=asyncio, os=os, Dict=Dict, List=List,
          Response=Response, abort=abort, aiohttp=aiohttp, STEAM_API_KEY='k',
          app=Flask('t', root_path='.'))
exec(grab("# === Redirect-страницы", "def run_flask"), ns)
exec(grab("# === Steam Lobby ===", "async def get_lobby_from_profile"), ns)

p, u = ns['parse_lobby_link'], ns['web_join_url']
assert p("steam://joinlobby/730/109775241234567890/76561198000000000")['kind'] == 'lobby'
assert p("steam://connect/1.2.3.4:27015")['kind'] == 'connect'
for bad in ("steam://joinlobby/730/1/2 && calc", "javascript:alert(1)", "steam://joinlobby/730/1/2\nfoo", ""):
    assert p(bad) is None, bad
assert u(p("steam://joinlobby/730/11/22")) == "https://bot.example.com/join/730/11/22"
assert u(p("steam://connect/1.2.3.4:27015")) == "https://bot.example.com/connect/1.2.3.4:27015"
print("parser/url ok")

c = ns['app'].test_client()
r = c.get('/join/730/109775241234567890/76561198000000000')
assert r.status_code == 200 and 'steam://joinlobby/730/109775241234567890/76561198000000000' in r.get_data(as_text=True)
assert c.get('/join/730/abc/1').status_code == 404
assert c.get('/connect/1.2.3.4:27015').status_code == 200
assert c.get('/connect/x"><script>alert(1)</script>').status_code in (400, 404)
print("flask ok")

# --- get_lobby_from_profile с подменой зависимостей ---
fn_src = grab("async def get_lobby_from_profile", "\n\n\n") if False else src[src.index("async def get_lobby_from_profile"):]
fn_src = fn_src[:fn_src.index("\nasync def set_server_lang")]

class FakeResp:
    def __init__(self, status, payload): self.status, self._p = status, payload
    async def json(self): return self._p
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass
class FakeSession:
    payload, status = {}, 200
    def __init__(self, *a, **k): pass
    def get(self, *a, **k): return FakeResp(FakeSession.status, FakeSession.payload)
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass

async def get_profile(_): return {'steam_url': 'https://steamcommunity.com/profiles/76561198000000000'}
async def resolve_steamid(_): return '76561198000000000'
class FakeAio:
    ClientSession = FakeSession; ClientTimeout = aiohttp.ClientTimeout
    ClientError = aiohttp.ClientError
ns.update(aiohttp=FakeAio, get_profile=get_profile, resolve_steamid=resolve_steamid,
          parse_steam_url=lambda x: '76561198000000000')
exec(fn_src, ns)
f = ns['get_lobby_from_profile']

def run(payload, status=200, uid=1):
    FakeSession.payload, FakeSession.status = {'response': {'players': [{'steamid': '76561198000000000', **payload}]}}, status
    ns['_lobby_cache'].clear()
    return asyncio.run(f(uid))

base = {'communityvisibilitystate': 3, 'gameid': '730', 'gameextrainfo': 'CS2'}
r = run({**base, 'lobbysteamid': '109775241234567890'})
assert r['full_link'] == 'steam://joinlobby/730/109775241234567890/76561198000000000', r
r = run({**base, 'gameserverip': '1.2.3.4:27015'}); assert r['kind'] == 'connect', r
assert run({**base, 'gameserverip': '0.0.0.0:0'})['error'] == 'game_no_lobby'
assert run(base)['error'] == 'game_no_lobby'
assert run({'communityvisibilitystate': 3})['error'] == 'not_in_game'
assert run({'communityvisibilitystate': 1})['error'] == 'profile_private'
assert run(base, status=500)['error'] == 'api_error'
print("get_lobby_from_profile ok")
