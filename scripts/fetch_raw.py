#!/usr/bin/env python3
"""Télécharge dans data/raw/ les checklists (analyze), cotes (odds) et rapprochements (mapping/detect) de CardVaults
pour les produits de scripts/build_catalog.py (lecture seule). Puis: build_catalog.py, build_sales.py.
Usage: python3 scripts/fetch_raw.py
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from build_catalog import PRODUCTS  # noqa: E402

API = 'https://checklist-api.cardvaults.app/api'
RAW = ROOT / 'data' / 'raw'
RAW.mkdir(parents=True, exist_ok=True)


def call(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={'User-Agent': 'curl/8', 'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


for pid, (label, _short, checklist, has_odds) in PRODUCTS.items():
    body = {'sport_key': 'nba', 'checklist_ids': [checklist], 'master_key': 'parquet_master/nba.parquet'}
    (RAW / f'{pid}.json').write_text(json.dumps(call('/analyze', body)))
    if has_odds or pid == 'stadium':
        (RAW / f'{pid}_odds.json').write_text(json.dumps(call(f'/odds/nba/{checklist}')))
        (RAW / f'{pid}_map.json').write_text(json.dumps(call('/odds/mapping/detect', body)))
    print('ok', label)

# classes de rookies par saison (table de l'app checklist, GET /api/rookies/nba)
(RAW / 'rookies.json').write_text(json.dumps(call('/rookies/nba')))
print('ok rookies')
