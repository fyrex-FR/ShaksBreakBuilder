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

out = {
    'sources': [dict(id=sid, base=bases[sid], n=sum(1 for s in sales if s['s'] == sid), **meta) for sid, meta in SOURCES.items()],
    'sales': sales,
    'unmatched': unmatched,
    'shaks_team_spots': {'base': bases['Shaks Stadium demi-case'], 'spots': team_spots},
}
(ROOT / 'data' / 'sales.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
print('ventes:', len(sales), '| sources:', len(out['sources']), '| non rapprochées:', len(unmatched))
for s in out['sources']:
    print(' ', s['id'], s['n'], s['base'])
