"""Проверка логики мониторинга скидок и автослежения за лобби на заглушках (без Discord/Steam)."""
import asyncio, json, re, sys, time, types
from typing import Dict, List
from bs4 import BeautifulSoup

try:
    import aiohttp
except ImportError:
    aiohttp = types.ModuleType('aiohttp')
    class ClientError(Exception): pass
    class ClientTimeout:
        def __init__(self, total=None): self.total = total
    aiohttp.ClientError, aiohttp.ClientTimeout, aiohttp.ClientSession = ClientError, ClientTimeout, object
    sys.modules['aiohttp'] = aiohttp

src = open('bot.py', encoding='utf-8').read()
def grab(start, end):
    i = src.index(start); return src[i:src.index(end, i)]

class FakeEmbed:
    def __init__(self, **kw): self.kw = kw
    def set_image(self, **k): pass
    def set_thumbnail(self, **k): pass
    def set_footer(self, **k): pass
    timestamp = None

ns = dict(asyncio=asyncio, json=json, re=re, time=time, Dict=Dict, List=List, aiohttp=aiohttp,
          BeautifulSoup=BeautifulSoup, Embed=FakeEmbed, utcnow=lambda: None, DISCOUNT_CHANNEL_ID=1)
exec(grab("# === Steam Discount API Functions ===", "async def get_discount_channel"), ns)

# --- _is_free_promo_item
f = ns['_is_free_promo_item']
assert f({'discount_percent': 100})
assert f({'final_price': 0, 'original_price': 999})
assert not f({'discount_percent': 50, 'final_price': 500, 'original_price': 1000})
assert not f({'final_price': 0, 'original_price': 0})   # постоянный F2P
print("candidate filter ok")

# --- поиск: бандлы, не-100%, пагинация
html = """
<a data-ds-appid="111"><div class="discount_pct">-100%</div></a>
<a data-ds-appid="222,333"><div class="discount_pct">-100%</div></a>
<a data-ds-appid="444"><div class="discount_pct">-50%</div></a>
<a data-ds-appid="555"></a>"""
calls = []
async def fake_json(session, url, params=None, retries=2):
    calls.append((url, params))
    if 'search/results' in url:
        return {'results_html': html, 'total_count': 4}
    if 'featuredcategories' in url:
        return {'specials': {'items': [{'id': 777, 'discount_percent': 100}, {'id': 888, 'discount_percent': 20}]}}
    if '/api/featured/' in url:
        return {'specials': {'items': [{'id': 111, 'discount_percent': 100}]}}
    if 'appdetails' in url:
        a = params['appids']
        data = {
            111: {'name': 'Free Game', 'type': 'game', 'price_overview': {'initial': 1999, 'final': 0, 'discount_percent': 100}},
            777: {'name': 'F2P Game', 'type': 'game', 'price_overview': {'initial': 0, 'final': 0, 'discount_percent': 0}},
        }.get(a)
        return {str(a): {'success': bool(data), 'data': data or {}}}
    if 'GetItems' in url:
        return {'response': {'store_items': [{'appid': 111, 'best_purchase_option': {'active_discounts': [{'discount_end_date': 1800000000}]}}]}}
ns['_get_json'] = fake_json

async def main():
    s = None
    found = await ns['search_free_promo_candidates'](s)
    assert found == {111}, found           # бандл 222,333 и -50% отброшены
    assert len(calls) == 1                  # total_count=4 -> одна страница
    class Sess:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
    ns['aiohttp'] = types.SimpleNamespace(ClientSession=lambda **k: Sess(), ClientTimeout=aiohttp.ClientTimeout,
                                          ClientError=aiohttp.ClientError)
    games = await ns['check_free_promotions']()
    assert [g['appid'] for g in games] == [111], games     # F2P (777) отфильтрован
    assert games[0]['promo_end'] == 1800000000 and games[0]['original_price'] == 19.99
    print("check_free_promotions ok:", games[0]['name'], games[0]['promo_end'])
    e = ns['build_discount_embed'](games[0]); assert '<t:1800000000:R>' in e.kw['description']
    print("embed ok")
asyncio.run(main())
