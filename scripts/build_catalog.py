#!/usr/bin/env python3
"""Construit data/catalog.json (cartes par joueur, sets, formats, ballon) depuis les instantanés CardVaults.

Entrée (data/raw/, ignoré par Git, produit par refresh_catalog.py): <produit>.json (POST /api/analyze),
<produit>_odds.json (GET /api/odds/nba/<id>), <produit>_map.json (POST /api/odds/mapping/detect).
Sortie: data/catalog.json (versionné). Usage: python3 scripts/build_catalog.py
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.legends import LEGENDS_EXTRA  # noqa: E402
from core.names import KNOWN_OPEN, SURNAME_ONLY, audit_names, fold, loose_key, player_key, split_players  # noqa: E402

RAW = ROOT / 'data' / 'raw'
SEASON = '2025-26'

# id interne -> (libellé, sigle, id checklist CardVaults, a des cotes)
PRODUCTS = {
    'chromeblack': ('Chrome Black', 'CB', '2025-26-topps-chrome-black-basketball-checklist', True),
    'inception': ('Inception', 'INC', '2025-26-topps-inception-basketball-checklist', True),
    'pristine': ('Pristine', 'PRI', '2025-26-topps-pristine-basketball-checklist', True),
    'hoops': ('Hoops', 'HOO', '2025-26-topps-nba-hoops-basketball-checklist', True),
    'update': ('Chrome Update', 'UPD', '2025-26-topps-chrome-update-basketball-checklist', True),
    'stadium': ('Stadium Club', 'STA', '2025-26-topps-stadium-club-basketball-checklist', True),
    'underwraps': ('Under Wraps (ballon)', 'BAL', '2025-26-fanatics-under-wraps-nba-basketballs-vol-i-checklist', False),
}
# priorité pour l'équipe actuelle (Update = maillots de milieu de saison)
TEAM_PRIORITY = ['update', 'stadium', 'hoops', 'pristine', 'inception', 'chromeblack', 'underwraps']

FORMAT_LABELS = {
    'hobby': 'Hobby', 'jumbo': 'Jumbo', 'mega': 'Mega', 'value': 'Value / blaster', 'hanger': 'Hanger',
    'fanatics': 'Fanatics', 'delight': 'Delight', 'sapphire': 'Sapphire', 'promo': 'Promo', 'fdi': 'First Day Issue',
    'instant_packs': 'Instant packs', 'members_only': 'Members Only', 'ballon': 'Ballon',
    # Stadium Club (cotes Topps en PDF)
    'club_super': 'Club Super Box', 'fat_pack': 'SC Fat Pack', 'members_club_super': 'Members Only Club Super Box',
}
FORMAT_ORDER = list(FORMAT_LABELS)

# Corrections de type par rapport à CardVaults (l'outil seulement, rien n'est écrit en prod)
TYPE_OVERRIDES = {
    ('hoops', 'Hoops Signs'): 'auto',
    ('hoops', 'Hoops Rookie First Signs'): 'auto',
    ('hoops', 'Hoops Rookie Duals'): 'auto',
    ('hoops', 'Hoops Rookie Triples'): 'auto',
    ('hoops', 'Hoops Rookie/Veteran Duals'): 'auto',
    ('pristine', 'Personal Endrosements'): 'auto',
    ('pristine', 'Pristine Pieces Autograph Relics'): 'auto_memo',
}
# Set de la checklist -> set de la feuille de cotes quand CardVaults ne le rapproche pas seul
ODDS_MANUAL = {
    ('inception', 'Base RC'): 'Base',
    ('inception', 'Rookie Relic Autograph Booklets'): 'Rookie Relic Booklet Autographs',
    ('pristine', 'Base RC'): 'Base',
    ('pristine', 'Personal Endrosements'): 'Personal Endorsements Autographs',
    ('hoops', 'Base - All-Stars'): 'Base',
    ('hoops', 'Base - Highlights'): 'Base',
    ('update', 'Base - Denim Tear'): 'Base',
    ('update', 'Rookie Lava Lamp Autographs'): 'Rookie Autographs',
}
SET_NOTES = {
    ('inception', 'Persistent Marks'): 'Classé auto-memo par CardVaults: à vérifier (signature sur carte ou relique ?)',
    ('inception', 'Dual Rookie Autographed Relics'): 'Pas de cote publiée',
    ('pristine', 'Pristine Pair Dual Autographs'): 'Pas de cote publiée; duals = 2 joueurs sur une carte',
    ('pristine', 'Clean Court'): 'Pas de cote publiée',
    ('hoops', 'Hoops Rookie Duals'): 'Pas de cote publiée; corrigé en auto',
    ('hoops', 'Hoops Rookie Triples'): 'Pas de cote publiée; corrigé en auto',
    ('hoops', 'Hoops Rookie/Veteran Duals'): 'Pas de cote publiée; corrigé en auto',
    ('update', 'Rookie Lava Lamp Autographs'): 'Rapproché du set de cotes « Rookie Autographs » (à confirmer)',
    ('update', 'Base - Denim Tear'): 'Rapproché du set de cotes « Base » (parallèle Denim Tears, toutes boxes)',
    ('pristine', 'Pristine Pieces Autograph Relics'): 'CardVaults dit auto, corrigé en auto-memo (relique + auto)',
    ('pristine', 'Personal Endrosements'): 'CardVaults dit base, corrigé en auto (cotes: Personal Endorsements Autographs)',
    ('hoops', 'Hoops Signs'): 'CardVaults dit base, corrigé en auto',
    ('hoops', 'Hoops Rookie First Signs'): 'CardVaults dit base, corrigé en auto',
    ('stadium', 'Base Cards I Autograph Variation'): 'Cote du PDF Topps « Base Card Autographs » (ne distingue pas I et II)',
    ('stadium', 'Base Cards II Autograph Variation'): 'Cote du PDF Topps « Base Card Autographs » (ne distingue pas I et II)',
    ('stadium', 'Base Members Only II'): 'Cote du PDF Topps « Base Members Only » (ne distingue pas I et II)',
    ('chromeblack', 'Base'): 'Cotes Chrome Black = autos seulement: les autres sets sont supposés présents',
}


def load(name):
    return json.load(open(RAW / f'{name}.json'))


def classify(product, box_type, sample):
    if (product, box_type) in TYPE_OVERRIDES:
        return TYPE_OVERRIDES[(product, box_type)]
    ht, cat = sample['Hit Type'], sample['Category']
    if ht == 'auto_mem':
        return 'auto_memo'
    if ht == 'auto':
        return 'auto'
    if ht == 'mem':
        return 'memo'
    if 'Case Hit' in cat:
        return 'case_hit'
    low = box_type.lower()
    if box_type in ('Base', 'Base RC') or low.startswith('base ') or 'base card' in low or 'image variation' in low or 'design variation' in low:
        return 'base'
    return 'insert'


def main():
    analyze = {p: load(p) for p in PRODUCTS}
    odds = {p: load(p + '_odds') for p, v in PRODUCTS.items() if v[3] and p != 'stadium'}
    # Stadium Club: CardVaults n'a pas de cotes; elles viennent du PDF Topps (scripts/build_stadium_odds.py)
    odds['stadium'] = json.load(open(ROOT / 'data' / 'odds-source' / 'stadium_odds.json'))
    maps = {}
    for p in odds:
        try:
            maps[p] = load(p + '_map')['checklists'][0]['resolved']
        except Exception:
            maps[p] = {}

    def groups_of(product, box_type):
        """Formats où le set existe d'après les cotes; None = pas de cote."""
        if product == 'chromeblack':
            return ['hobby']
        if product == 'underwraps':
            return ['ballon']
        sheet = odds[product]['set_summaries']
        name = ODDS_MANUAL.get((product, box_type)) or maps[product].get(box_type) or (box_type if box_type in sheet else None)
        if name and name in sheet:
            return sorted(sheet[name]['groups_present'], key=FORMAT_ORDER.index)
        return None

    # --- formats par produit
    formats = {}
    for p in PRODUCTS:
        if p == 'chromeblack':
            fs = ['hobby']
        elif p == 'underwraps':
            fs = ['ballon']
        else:
            used = set()
            for s in odds[p]['set_summaries'].values():
                used |= set(s['groups_present'])
            fs = [f for f in FORMAT_ORDER if f in used]
        formats[p] = [{'key': f, 'label': FORMAT_LABELS[f]} for f in fs]

    # --- sets
    sets = []
    set_type = {}
    for p, a in analyze.items():
        by = collections.defaultdict(list)
        for c in a['cards']:
            by[c['Box Type']].append(c)
        for bt, cs in sorted(by.items()):
            typ = classify(p, bt, cs[0])
            set_type[(p, bt)] = typ
            cv = cs[0]['Hit Type'] if cs[0]['Hit Type'] != 'none' else ('case_hit' if 'Case Hit' in cs[0]['Category'] else 'base/insert')
            sets.append({'product': p, 'set': bt, 'type': typ, 'type_cardvaults': cv, 'cards': len(cs),
                         'groups': groups_of(p, bt), 'note': SET_NOTES.get((p, bt), '')})

    # --- joueurs et cartes
    team_keys = {fold(c['Team']) for a in analyze.values() for c in a['cards']}
    team_label = {fold(c['Team']): c['Team'] for a in analyze.values() for c in a['cards']}
    players = {}
    cards = []  # [clé joueur, produit, set, dual]
    team_cards = []  # [équipe, produit, set]
    for p, a in analyze.items():
        if p == 'underwraps':
            continue
        for c in a['cards']:
            parts = split_players(c['Player'])
            if len(parts) == 1 and fold(parts[0]) in team_keys:
                team_cards.append([team_label[fold(parts[0])], p, c['Box Type']])
                continue
            for nm in parts:
                k = player_key(nm)
                pl = players.setdefault(k, {'name': collections.Counter(), 'teams': {}, 'rookie': False})
                pl['name'][nm] += 1
                pl['teams'].setdefault(p, collections.Counter())[c['Team']] += 1
                # repli si le joueur n'est pas dans la table des rookies: carte RC à un seul joueur
                # (« Hoops Rookie/Veteran Duals » mélange un rookie et un vétéran)
                if len(parts) == 1 and ('RC' in c['Box Type'] or 'Rookie' in c['Box Type']):
                    pl['rookie'] = True
                cards.append([k, p, c['Box Type'], 1 if len(parts) > 1 else 0])

    # --- ballon Under Wraps
    BT = {'Single Signed': 'single', 'Inscribed': 'inscrit', 'Art': 'art', 'Game-Used': 'gameused'}
    ball = collections.defaultdict(lambda: {'single': 0, 'inscrit': 0, 'art': 0, 'gameused': 0, 'duo': [], 'groupe': [], 'name': None, 'team': None})
    team_lots = collections.defaultdict(list)
    for c in analyze['underwraps']['cards']:
        bt, raw, team = c['Box Type'], c['Player'], c['Team']
        if bt in BT:
            b = ball[player_key(raw)]
            b[BT[bt]] += 1
            b['name'] = b['name'] or raw
            b['team'] = b['team'] or team
        elif bt == 'Multi-Signed':
            parts = split_players(raw)
            if len(parts) == 2:
                for i, nm in enumerate(parts):
                    b = ball[player_key(nm)]
                    b['duo'].append(parts[1 - i])
                    b['name'] = b['name'] or nm
                    b['team'] = b['team'] or team   # équipe du ballon, utilisée seulement si les cartes n'en donnent pas
            elif len(parts) >= 3:
                for nm in parts:
                    nm = SURNAME_ONLY.get(fold(nm), nm)
                    b = ball[player_key(nm)]
                    b['groupe'].append(raw)
                    b['name'] = b['name'] or nm
            else:
                team_lots[team].append(raw)
    for k, b in ball.items():
        players.setdefault(k, {'name': collections.Counter({b['name'] or k: 1}), 'teams': {}, 'rookie': False})

    # RC: classe de rookies de la saison d'après la table de l'app checklist; le repli Topps ne sert que pour les joueurs absents de la table
    season_year = int(SEASON[:4])
    rookie_years = collections.defaultdict(set)
    for r in load('rookies')['rookies']:
        rookie_years[loose_key(player_key(r['player_name']))].add(r['year_start'])
    rookie_src = collections.Counter()
    for k, pl in players.items():
        years = rookie_years.get(loose_key(k))
        if years:
            pl['rookie'] = season_year in years
            rookie_src['table'] += 1
        elif pl['rookie']:
            rookie_src['repli Topps'] += 1
    print('RC:', dict(rookie_src), '| total', sum(pl['rookie'] for pl in players.values()))

    # légendes: Hall of Fame (clé exacte: « Gary Payton II » n'est pas « Gary Payton ») + retraités reconnus
    hof = json.load(open(ROOT / 'data' / 'legends-source' / 'HOF.json'))
    legend_keys = {player_key(x['name']) for x in hof} | {player_key(n) for n in LEGENDS_EXTRA}
    missing = sorted(n for n in LEGENDS_EXTRA if player_key(n) not in players)
    if missing:
        print('ATTENTION légendes absentes du catalogue (nom différent ?):', missing)

    out_players = {}
    for k, pl in players.items():
        team = ''
        for p in TEAM_PRIORITY:
            if p in pl['teams']:
                t = pl['teams'][p].most_common(1)[0][0]
                if t and 'Multi' not in t:
                    team = t
                    break
        b = ball.get(k)
        if not team and b and b['team'] and 'Multi' not in b['team']:
            team = b['team']
        ballon = None
        if b:
            nominatif = bool(b['single'] or b['inscrit'] or b['art'] or b['gameused'])
            kind = 'nominatif' if nominatif else ('duo' if b['duo'] else ('groupe' if b['groupe'] else None))
            det = []
            if b['single']: det.append('signé')
            if b['inscrit']: det.append('inscrit')
            if b['art']: det.append('art 1/1')
            if b['gameused']: det.append('game-used')
            if b['duo']: det.append('duo avec ' + ', '.join(sorted(set(b['duo']))))
            if b['groupe']: det.append('lot: ' + ' | '.join(sorted(set(b['groupe']))))
            ballon = {'type': kind, 'detail': ' ; '.join(det)}
        out_players[k] = {'name': pl['name'].most_common(1)[0][0], 'team': team, 'rookie': pl['rookie'], 'ballon': ballon,
                          'legende': k in legend_keys}

    # garde-fou: typos probables dans les noms des checklists (YJaylon, banchero, ё cyrillique, noms presque identiques)
    all_names = {nm for a in analyze.values() for c in a['cards'] for nm in split_players(c['Player'])}
    name_warnings = [f'{n}: {why}' for n, why in audit_names(all_names) if n not in KNOWN_OPEN]
    for w in name_warnings:
        print('ATTENTION nom suspect:', w)

    # garde-fou: un joueur sans équipe ni carte est presque toujours un nom mal rapproché
    orphans = [v['name'] for k, v in out_players.items() if not v['team']]
    if orphans:
        print('ATTENTION joueurs sans équipe (nom mal rapproché ?):', orphans)

    # « NBA/Multi-équipes » = lots de ballon sans équipe: pas une équipe pour un spot
    team_lots = {t: l for t, l in team_lots.items() if 'Multi' not in t}
    teams = sorted({p['team'] for p in out_players.values() if p['team']} | set(team_lots))
    catalog = {
        'version': 1,
        'season': SEASON,
        'name_warnings': name_warnings,
        'products': {p: {'label': v[0], 'short': v[1], 'checklist': v[2], 'has_odds': v[3], 'formats': formats[p]} for p, v in PRODUCTS.items()},
        'sets': sets,
        'players': out_players,
        'cards': cards,
        'team_cards': team_cards,
        'team_lots': {t: sorted(set(l)) for t, l in team_lots.items()},
        'teams': teams,
        # composition du break de départ donnée par Xavier (modifiable dans l'outil)
        'default_break': [
            {'product': 'chromeblack', 'format': 'hobby', 'qty': 1, 'unit_price': 499},
            {'product': 'inception', 'format': 'hobby', 'qty': 1, 'unit_price': 700},
            {'product': 'pristine', 'format': 'hobby', 'qty': 1, 'unit_price': 1200},
            {'product': 'hoops', 'format': 'jumbo', 'qty': 1, 'unit_price': 500},
            {'product': 'update', 'format': 'hobby', 'qty': 1, 'unit_price': 900},
            {'product': 'underwraps', 'format': 'ballon', 'qty': 1, 'unit_price': 500},
            {'product': 'update', 'format': 'mega', 'qty': 5, 'unit_price': 150},
            {'product': 'stadium', 'format': 'mega', 'qty': 5, 'unit_price': 65},
        ],
    }
    (ROOT / 'data' / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, separators=(',', ':')))
    print('catalog.json:', len(out_players), 'joueurs,', len(cards), 'cartes,', len(sets), 'sets,', len(teams), 'équipes')


if __name__ == '__main__':
    main()
