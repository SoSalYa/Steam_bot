"""Проверка разбора ответа Epic Games на заглушках."""
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List

src = open('bot.py', encoding='utf-8').read()
i = src.index("def _parse_epic_date"); j = src.index("async def fetch_epic_free_games")
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
ns = dict(datetime=datetime, timezone=timezone, timedelta=timedelta, List=List, Dict=Dict, utcnow=lambda: NOW)
exec(src[i:j], ns)
parse = ns['parse_epic_free_games']

def offer(pct, start, end):
    return {'promotionalOffers': [{'promotionalOffers': [
        {'startDate': start, 'endDate': end, 'discountSetting': {'discountPercentage': pct}}]}]}

def game(title, promos, orig=2999, **kw):
    return {'id': title, 'title': title, 'productSlug': kw.get('slug', 'free-game/home'),
            'price': {'totalPrice': {'originalPrice': orig, 'fmtPrice': {'originalPrice': '$29.99'}}},
            'promotions': promos, 'keyImages': [{'type': 'OfferImageWide', 'url': 'http://img'}], 'description': 'desc'}

data = {'data': {'Catalog': {'searchStore': {'elements': [
    game('Free Now', offer(0, '2026-12-03T00:00:00.000Z', '2026-12-10T16:00:00.000Z')),
    game('Half Off', offer(50, '2026-12-03T00:00:00.000Z', '2026-12-10T16:00:00.000Z')),
    game('Starts Later', offer(0, '2026-12-10T16:00:00.000Z', '2026-12-17T16:00:00.000Z')),
    game('Already Over', offer(0, '2026-11-20T00:00:00.000Z', '2026-12-01T16:00:00.000Z')),
    game('Mystery Game', offer(0, '2026-12-03T00:00:00.000Z', '2026-12-10T16:00:00.000Z'), orig=0),
    {'title': 'Broken', 'price': None, 'promotions': None},            # None-поля не должны ронять разбор
    {'title': 'NoPromos', 'price': {'totalPrice': {'originalPrice': 5}}, 'promotions': {'promotionalOffers': []}},
    game('No Slug', offer(0, '2026-12-03T00:00:00.000Z', None), slug=None),
]}}}}
res = parse(data, NOW)
assert [g['title'] for g in res] == ['Free Now', 'No Slug'], [g['title'] for g in res]
assert res[0]['url'] == 'https://store.epicgames.com/p/free-game'
assert res[0]['end'] == datetime(2026, 12, 10, 16, 0, tzinfo=timezone.utc)
assert res[1]['end'] is None and res[1]['url'].endswith('/free-games')
assert parse({}, NOW) == [] and parse({'data': {'Catalog': None}}, NOW) == []
print("epic parsing ok")
