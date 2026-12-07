#!/usr/bin/env python3
"""Construit data/sales.json (prix de spots réellement vendus, sans acheteur) depuis data/sales-source/.

Les ventes viennent de la grille PYP établie le 2026-11-30 (observations ligne à ligne) + le demi-case Stadium de Shaks.
Usage: python3 scripts/build_sales.py   (après build_catalog.py)
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.names import clean_sale_name, loose_key, player_key  # noqa: E402

SRC = ROOT / 'data' / 'sales-source'
catalog = json.load(open(ROOT / 'data' / 'catalog.json'))
players = catalog['players']
by_loose = {}
for k in players:
    by_loose.setdefault(loose_key(k), []).append(k)


def resolve(name):
    k = player_key(clean_sale_name(name))
    if k in players:
        return k
    c = by_loose.get(loose_key(k), [])
    return c[0] if len(c) == 1 else None


SOURCES = {
    'Drew Hobby': dict(name='Drew — Stadium 6 hobby', kind='pyp', composition='PYP complet, 6 hobby Stadium Club'),
    'Drew Value': dict(name='Drew — Stadium 40 value', kind='pyp', composition='PYP complet, 40 value Stadium Club'),
    'JPG Five Star': dict(name='JPG Skycard — Five Star', kind='pyp', composition='PYP complet, 1 case Five Star (3 boxes à 3 000 €, nombre de boxes non précisé au titre)'),
    'LD Five Star': dict(name='LDCollector — Five Star', kind='pyp', composition='PYP complet, 1 full case Five Star (3 boxes à 3 000 €, nombre non précisé au titre)'),
    'Zo Hobby mixte': dict(name='Zo20 — Stadium case hobby (sans base)', kind='mixte', composition='Mixte joueurs/équipes, 1 case hobby, base non expédiée'),
    'Zo Members 1': dict(name='Zo20 — Stadium Members Only 1 case', kind='mixte', composition='Mixte joueurs/équipes, 1 case Members Only'),
    'Zo Members 2': dict(name='Zo20 — Stadium Members Only 2 cases', kind='mixte', composition='Mixte joueurs/équipes, 2 cases Members Only'),
    'Shaks Stadium demi-case': dict(name='Shaks — Stadium demi-case', kind='mixte', composition='Mixte joueurs/équipes, demi-case hobby (6 boxes à 255 €)'),
}

sales, unmatched = [], {}
bases = {}
obs = list(csv.DictReader(open(SRC / 'observations-pyp-5374-fivestar-3000.csv', encoding='utf-8-sig')))
for r in obs:
    if r['raison_exclusion'] or r['source'] == 'Zo 5 cases' or not r['normalise_5374_eur'] or r['source'] not in SOURCES:
        continue
    bases[r['source']] = float(r['base_boxes_eur'])
    SOURCES[r['source']]['break_id'] = r['break_id']
    k = resolve(r['joueur'])
    if k is None:
        unmatched[r['joueur']] = unmatched.get(r['joueur'], 0) + 1
        continue
    sales.append({'k': k, 's': r['source'], 'p': float(r['prix_eur']), 'l': r['titre_brut']})

# Shaks: demi-case Stadium (spots « Joueur-ÉQUIPE », « ÉQUIPE », « ÉQUIPE-OTHERS »)
shaks = json.loads((SRC / 'shaks_6686132.json').read_text().strip().splitlines()[0])
spots = json.loads(shaks['spots']) if isinstance(shaks['spots'], str) else shaks['spots']
bases['Shaks Stadium demi-case'] = 6 * 255.0
SOURCES['Shaks Stadium demi-case']['break_id'] = shaks['result_id']
team_spots = []
for title, _t, price, _rc in spots:
    if '-' in title and not title.isupper():
        nm, team = title.rsplit('-', 1)
        k = resolve(nm.strip())
        if k is None:
            unmatched[nm] = unmatched.get(nm, 0) + 1
        else:
            sales.append({'k': k, 's': 'Shaks Stadium demi-case', 'p': float(price), 'l': title})
    else:
        label = re.sub(r'-others$', '', title, flags=re.I).strip()
        team_spots.append({'spot': title, 'team_label': label.title(), 'p': float(price), 'others': title.upper().endswith('-OTHERS')})

# --- Flagship 2026-27: PYP NBA complets (bilans BreakRadar, sans acheteur). Valeur des boxes = barème de référence BreakRadar
# (hobby 199, jumbo 299, mega 69, value 36, hanger 19); compositions lues dans les titres/descriptions, jamais inventées.
REF = dict(hobby=199.0, jumbo=299.0, mega=69.0, value=36.0, hanger=19.0)
FLAG = {
    'wn-6242301': ('Drew Flagship 6 jumbo (8/11)', 'Drew', 'PYP complet, 6 jumbo (1 case)', dict(jumbo=6)),
    'wn-6301337': ('Drew Flagship 6 jumbo (11/11)', 'Drew', 'PYP complet, 6 jumbo (1 case)', dict(jumbo=6)),
    'wn-6301571': ('Drew Flagship 12 hobby', 'Drew', 'PYP complet, 12 hobby (1 case)', dict(hobby=12)),
    'wn-6369803': ('Drew Flagship 6 jumbo + 40 value', 'Drew', 'PYP complet, 6 jumbo + 40 value', dict(jumbo=6, value=40)),
    'wn-6451201': ('Drew Flagship 40 mega', 'Drew', 'PYP complet, 40 mega (2 cases)', dict(mega=40)),
    'wn-5718377': ('Lyxis Flagship 12 hobby', 'Lyxis', 'PYP complet, 12 hobby (1 case)', dict(hobby=12)),
    'wn-5749993': ('Troisième Base Flagship 12 hobby', 'Troisième Base', 'PYP complet, 12 hobby (1 case)', dict(hobby=12)),
    'wn-6311120': ('Shaks Flagship 41 boxes', 'Shaks', 'PYP complet, 6 hobby + 3 jumbo + 20 value + 12 hanger', dict(hobby=6, jumbo=3, value=20, hanger=12)),
    'wn-6294616': ('King & Mamba Flagship case hanger', 'King & Mamba', 'PYP complet, case hanger (24 hangers, déduit du titre)', dict(hanger=24)),
}


def flag_name(t):
    t = re.sub(r'^PYP\s*-\s*', '', t.strip())
    t = re.split(r'\s+-\s+|\s+\(|\s+\+\s+', t)[0]
    return re.sub(r'\s+RC$', '', t).strip()


flag_unmatched = {}
for line in open(SRC / 'flagship-2627.jsonl', encoding='utf-8'):
    r = json.loads(line)
    sid = FLAG[r['id']][0]
    base = sum(REF[k] * n for k, n in FLAG[r['id']][3].items())
    bases[sid] = base
    SOURCES[sid] = dict(name=FLAG[r['id']][0], kind='pyp', composition=FLAG[r['id']][2], season='2026-27', break_id=r['id'])
    for title, price in r['spots']:
        nm = flag_name(title)
        k = player_key(clean_sale_name(nm))
        k = k if k in players else (resolve(nm) or k)
        if k not in players:
            flag_unmatched[nm] = flag_unmatched.get(nm, 0) + 1
        sales.append({'k': k, 's': sid, 'p': float(price), 'l': title})

out = {
    'sources': [dict(id=sid, base=bases[sid], n=sum(1 for s in sales if s['s'] == sid), **{'season': '2025-26', **meta}) for sid, meta in SOURCES.items()],
    'sales': sales,
    'unmatched': unmatched,
    'shaks_team_spots': {'base': bases['Shaks Stadium demi-case'], 'spots': team_spots},
}
(ROOT / 'data' / 'sales.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
print('Flagship non rapprochés (hors catalogue 25/26, rookies 26/27 ou équipes):', len(flag_unmatched), sorted(flag_unmatched)[:40])
print('ventes:', len(sales), '| sources:', len(out['sources']), '| non rapprochées:', len(unmatched))
for s in out['sources']:
    print(' ', s['id'], s['n'], s['base'])
