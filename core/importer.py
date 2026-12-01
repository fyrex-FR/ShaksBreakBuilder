"""Import à la demande d'une checklist CardVaults (n'importe quel sport) en « paquet » utilisable par le moteur de break.

Lecture seule: POST /analyze (cartes), GET /odds/<sport>/<id> et POST /odds/mapping/detect (formats de box), GET /rookies/<sport>.
Un paquet = les sets (type, formats), les cartes par joueur avec leur score CardVaults, les joueurs, les cartes d'équipe.
"""
import collections
import json
import re
import urllib.error
import urllib.request

from .names import fold, player_key, split_players

API = 'https://checklist-api.cardvaults.app/api'
BUNDLE_VERSION = 1

FORMAT_LABELS = {
    'hobby': 'Hobby', 'jumbo': 'Jumbo', 'mega': 'Mega', 'value': 'Value / blaster', 'hanger': 'Hanger', 'fanatics': 'Fanatics',
    'delight': 'Delight', 'sapphire': 'Sapphire', 'promo': 'Promo', 'fdi': 'First Day Issue', 'instant_packs': 'Instant packs',
    'members_only': 'Members Only', 'ballon': 'Ballon', 'club_super': 'Club Super Box', 'fat_pack': 'SC Fat Pack',
    'members_club_super': 'Members Only Club Super Box', 'box': 'Box',
}
# score CardVaults par défaut d'une carte quand il manque (sert au modèle de prix sans ventes)
FALLBACK_SCORE = {'base': 1.0, 'insert': 3.0, 'memo': 8.0, 'auto': 20.0, 'auto_memo': 28.0, 'case_hit': 44.0}


def call(path, body=None, timeout=120):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'User-Agent': 'curl/8', 'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def classify(box_type: str, sample: dict, overrides: dict | None = None) -> str:
    """Type d'un set: base | insert | case_hit | auto | memo | auto_memo (d'après Hit Type / Category CardVaults)."""
    if overrides and box_type in overrides:
        return overrides[box_type]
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
    if box_type in ('Base', 'Base RC') or low.startswith('base ') or low == 'base set' or 'base card' in low \
            or 'image variation' in low or 'design variation' in low:
        return 'base'
    return 'insert'


def season_start(year: str) -> int:
    m = re.match(r'(\d{4})', year or '')
    return int(m.group(1)) if m else 0


def clean_label(label: str) -> str:
    return re.sub(r'\s+Checklist$', '', (label or '').strip(), flags=re.I)


def short_label(label: str) -> str:
    """Code court (3 lettres) d'un produit: « 2025-26 Topps Stadium Club Chrome UEFA… » -> « SCC »."""
    label = re.sub(r'\b\d{4}(-\d{2,4})?\b', ' ', label or '')
    words = re.findall(r"[A-Za-zÀ-ÿ0-9']+", label)
    stop = {'topps', 'panini', 'checklist', 'basketball', 'soccer', 'football', 'baseball', 'the', 'of', 'and', 'x'}
    keep = [w for w in words if w.lower() not in stop] or words
    return ''.join(w[0] for w in keep[:3]).upper() or 'BOX'


def build_bundle(sport: str, checklist_id: str, meta: dict, master_key: str, fetch=call) -> dict:
    """Construit le paquet d'un produit à partir de l'API CardVaults. `meta` = ligne de /sports/<sport>/checklists."""
    analyze = fetch('/analyze', {'sport_key': sport, 'checklist_ids': [checklist_id], 'master_key': master_key}, 300)
    cards_raw = analyze['cards']
    label = clean_label(meta.get('display_name')) or checklist_id
    year = meta.get('year') or (cards_raw[0].get('Year') if cards_raw else '')
    y0 = season_start(year)

    # --- cotes: formats où chaque set peut sortir
    odds, resolved = None, {}
    try:
        odds = fetch(f'/odds/{sport}/{checklist_id}')
        try:
            resolved = fetch('/odds/mapping/detect', {'sport_key': sport, 'checklist_ids': [checklist_id], 'master_key': master_key})['checklists'][0]['resolved']
        except Exception:
            resolved = {}
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    by_set = collections.defaultdict(list)
    for c in cards_raw:
        by_set[c['Box Type']].append(c)

    if odds:
        sheet = odds['set_summaries']
        used = []
        for s in sheet.values():
            for g in s['groups_present']:
                if g not in used:
                    used.append(g)
        order = [g for g in FORMAT_LABELS if g in used] + sorted(g for g in used if g not in FORMAT_LABELS)
        formats = [{'key': g, 'label': FORMAT_LABELS.get(g, g.replace('_', ' ').title())} for g in order]
    else:
        formats = [{'key': 'box', 'label': 'Box'}]
    fkeys = [f['key'] for f in formats]

    def groups_of(set_name):
        if not odds:
            return fkeys, 'Pas de cotes publiées pour ce produit: tous les sets sont comptés dans la box'
        name = resolved.get(set_name) or (set_name if set_name in sheet else None)
        if name and name in sheet:
            return [g for g in fkeys if g in sheet[name]['groups_present']], ''
        return fkeys, 'Cote introuvable pour ce set: supposé présent dans tous les formats'

    sets = []
    set_type = {}
    for bt, cs in sorted(by_set.items()):
        typ = classify(bt, cs[0])
        set_type[bt] = typ
        cv = cs[0]['Hit Type'] if cs[0]['Hit Type'] != 'none' else ('case_hit' if 'Case Hit' in cs[0]['Category'] else 'base/insert')
        groups, note = groups_of(bt)
        sets.append({'set': bt, 'type': typ, 'type_cardvaults': cv, 'cards': len(cs), 'groups': groups, 'note': note})
    unresolved = sum(1 for s in sets if s['note'].startswith('Cote introuvable'))

    # --- joueurs et cartes
    team_keys = {fold(c['Team']): c['Team'] for c in cards_raw if c.get('Team')}
    players, cards, team_cards = {}, [], []
    for c in cards_raw:
        parts = split_players(c['Player'])
        score = float(c.get('Score') or 0) or FALLBACK_SCORE[set_type[c['Box Type']]]
        if len(parts) == 1 and fold(parts[0]) in team_keys:
            team_cards.append([team_keys[fold(parts[0])], c['Box Type']])
            continue
        for nm in parts:
            k = player_key(nm)
            pl = players.setdefault(k, {'name': collections.Counter(), 'teams': collections.Counter(), 'rc_topps': False})
            pl['name'][nm] += 1
            if c.get('Team') and 'Multi' not in c['Team']:
                pl['teams'][c['Team']] += 1
            if len(parts) == 1 and ('RC' in c['Box Type'] or 'Rookie' in c['Box Type']):
                pl['rc_topps'] = True
            cards.append([k, c['Box Type'], 1 if len(parts) > 1 else 0, round(score, 2)])

    # rookies: table de l'app checklist de la saison (si elle existe pour ce sport), sinon carte RC à un seul joueur
    table = {}
    try:
        for r in fetch(f'/rookies/{sport}').get('rookies', []):
            table.setdefault(player_key(r['player_name']), set()).add(r['year_start'])
    except Exception:
        table = {}
    out_players = {}
    for k, pl in players.items():
        years = table.get(k)
        rookie = (y0 in years) if years else pl['rc_topps']
        out_players[k] = {'name': pl['name'].most_common(1)[0][0], 'team': pl['teams'].most_common(1)[0][0] if pl['teams'] else '', 'rookie': bool(rookie)}
    teams = sorted({p['team'] for p in out_players.values() if p['team']} | {t for t, _ in team_cards})
    return {
        'version': BUNDLE_VERSION, 'sport': sport, 'id': checklist_id, 'label': label, 'short': short_label(label), 'year': year, 'year_start': y0,
        'checklist': checklist_id, 'has_odds': bool(odds), 'odds_unresolved': unresolved, 'formats': formats, 'sets': sets,
        'players': out_players, 'cards': cards, 'team_cards': team_cards, 'teams': teams,
    }
