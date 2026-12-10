"""Calcul de la vue d'un projet de break: cartes par joueur, prix vendus ramenés à la valeur du break, spots.

Fonctions pures: Engine(catalog, sales).view(doc) ne touche ni réseau ni base. Le « doc » est l'état modifiable
par l'utilisatrice (composition, sources de prix, mode, choix de spot, prix fixes).
"""
import copy
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from .names import ALIASES, fold

TYPES = ['base', 'insert', 'case_hit', 'auto', 'memo', 'auto_memo']
SPOTS = ('joueur', 'equipe', 'exclu')
DEFAULT_THRESHOLD = 12.0
NEIGHBORS = 15
# cartes spéciales NBA Debut (Chrome Update): pour beaucoup de joueurs, c'est leur seule carte
DEBUT_SETS = {('update', 'NBA Debut Patch'), ('update', 'NBA Debut Patch Autographs')}
DEFAULT_NO_MULT_BELOW = 3.0

# Ordre de passage dans l'export Whatnot (réglable dans l'onglet Export)
TIERS = ('petit', 'groupe', 'legende', 'rc', 'gros', 'star', 'equipe')
TIER_LABELS = {
    'petit': 'Petits et moyens', 'groupe': 'Groupes à toi', 'legende': 'Légendes', 'rc': 'RC petits et moyens',
    'gros': 'Gros joueurs', 'star': 'Super stars et gros RC', 'equipe': 'Spots équipe',
}
EXPORT_SORT_DEFAULT = {
    'mode': 'rythme',                                  # 'rythme' = catégories mélangées | 'tiers' = par blocs | 'prix' = du moins au plus cher
    'order': ['petit', 'groupe', 'legende', 'rc', 'gros', 'star'],   # 'equipe' s'y ajoute si team_spot = 'part'
    'sort': {'petit': 'equipe', 'groupe': 'prix', 'legende': 'prix', 'rc': 'prix', 'gros': 'prix', 'star': 'prix', 'equipe': 'equipe'},
    'pace': {'petit': 6, 'groupe': 1, 'legende': 2, 'rc': 1, 'gros': 1, 'star': 0, 'equipe': 1},   # spots par tour (mode rythme); 0 = à la fin
    'big_min': 10.0,                                   # gros joueur (hors RC): prix indicatif >=
    'rc_min': 30.0,                                    # gros RC: un rookie à partir de ce prix indicatif
    'star_min': 100.0,                                 # super star: prix indicatif >=
    'team_spot': 'fin',                                # 'fin' | 'debut' (dans le bloc de son équipe, parmi les petits) | 'part'
    'overrides': {},                                   # clé de spot ('j:<joueur>', 'e:<équipe>', 'g:<groupe>') -> catégorie forcée
    'pins': {},                                        # clé de spot -> 'debut' | 'fin': passe en premier / en dernier de sa catégorie, quel que soit le tri
    'start': {},                                       # mode rythme: catégorie -> n° du spot à partir duquel elle entre dans les tours (absent/0/1 = dès le début)
}
PINS = ('debut', 'fin')
SORT_CHOICES = ('equipe', 'prix', 'prix_desc', 'alpha')


def export_sort(doc: dict) -> dict:
    out = {**EXPORT_SORT_DEFAULT, **(doc.get('export_sort') or {})}
    out['sort'] = {**EXPORT_SORT_DEFAULT['sort'], **(out.get('sort') or {})}
    out['pace'] = {**EXPORT_SORT_DEFAULT['pace'], **(out.get('pace') or {})}
    out['start'] = {t: int(n) for t, n in (out.get('start') or {}).items() if t in TIERS and int(n or 0) > 1}
    order = [t for t in out['order'] if t in TIERS]
    if out['team_spot'] == 'part' and 'equipe' not in order:
        order.append('equipe')
    if out['team_spot'] != 'part':
        order = [t for t in order if t != 'equipe']
    out['order'] = order + [t for t in EXPORT_SORT_DEFAULT['order'] if t not in order and t != 'equipe']
    return out


def scale_price(p: float, factor: float, no_mult_below: float) -> float:
    """Prix vendu ramené à la valeur du break.

    Un spot vendu à 1-3 € n'a pas eu de bataille d'enchères: il part au plancher quelle que soit la taille du break, donc on ne le
    multiplie pas. Seule la part au-dessus du seuil est multipliée (courbe continue, pas de saut), avec un plancher à 1 €.
    no_mult_below = 0 redonne la proportionnalité pure.
    """
    if no_mult_below <= 0:
        return p * factor
    if p <= no_mult_below:
        return p
    return max(min(p, 1.0), no_mult_below + (p - no_mult_below) * factor)
NAME_MAX = 100

# Contenu du nom d'un spot exporté (réglable dans l'onglet Export). Les valeurs par défaut donnent le nom historique.
NAME_FORMAT_DEFAULT = {
    'team': 'full',        # équipe dans le nom d'un spot joueur: 'full' (Dallas Mavericks) | 'short' (Mavericks) | 'none'
    'rc': True,            # « RC » après le nom d'un rookie
    'auto': True,          # 23xAuto
    'auto_memo': True,     # 5xAutoRelic
    'memo': True,          # xRelic
    'case_hit': True,      # 14xCaseHit
    'insert': True,        # 30xInsert
    'base': True,          # « Base »
    'ballon': True,        # Ballon / BallonDuo (spots équipe: « + Ballon équipe »)
    'cartes': False,       # 82xCartes (total des cartes)
    # spots équipe et groupes (les autos y sont additionnées, relics comprises)
    'agg_label': True,     # « (équipe entière) » / « (reste de l'équipe) » dans un spot équipe
    'agg_auto': True,      # 35xAuto
    'agg_case_hit': True,  # 6xCaseHit
    'agg_insert': False,   # 15xInsert
    'agg_cartes': False,   # 94xCartes
    'agg_ballon': True,    # « + Ballon équipe »
}
CITY_PREFIXES = ('Los Angeles', 'San Antonio', 'Golden State', 'New York', 'New Orleans', 'Oklahoma City', 'Portland')


def _nba_teams() -> frozenset:
    try:
        return frozenset(json.loads((Path(__file__).resolve().parent.parent / 'data' / 'catalog.json').read_text())['teams'])
    except (OSError, ValueError, KeyError):
        return frozenset()


NBA_TEAMS = _nba_teams()


def short_team(team: str) -> str:
    """« Dallas Mavericks » -> « Mavericks », « Portland Trail Blazers » -> « Trail Blazers ». Hors NBA, le nom est gardé tel quel."""
    if NBA_TEAMS and team not in NBA_TEAMS:
        return team
    for c in CITY_PREFIXES:
        if team.startswith(c + ' '):
            return team[len(c) + 1:]
    return team.split(' ', 1)[1] if ' ' in team else team


def name_format(doc: dict) -> dict:
    return {**NAME_FORMAT_DEFAULT, **(doc.get('name_format') or {})}
DESC_MAX = 600
# Prix indicatif d'un joueur sans vente connue (autre sport que le basket, ou produit sans historique).
# prix / valeur du break = exp(A) * part^B, où part = poids des cartes du joueur / poids de toutes les cartes du break.
# Calibré sur les 117 joueurs NBA qui ont 3+ ventes (R² 0,60 en log). Il ignore la notoriété: il sous-estime les stars.
MODEL_WEIGHTS = {'base': 0.0, 'insert': 1.0, 'memo': 4.0, 'auto': 3.0, 'auto_memo': 3.0, 'case_hit': 20.0}
MODEL_A, MODEL_B = 0.0263, 1.0748


def _med(xs):
    return round(statistics.median(xs), 1) if xs else None


class Engine:
    def __init__(self, catalog: dict, sales: dict):
        self.cat = catalog
        self.sales_doc = sales
        self.sources = {s['id']: s for s in sales['sources']}
        self.sets = {(s['product'], s['set']): s for s in catalog['sets']}
        self.by_player_sales = defaultdict(list)
        for s in sales['sales']:
            self.by_player_sales[s['k']].append(s)
        self.cards_by_player = defaultdict(list)
        for k, p, st, dual in catalog['cards']:
            self.cards_by_player[k].append((p, st))
        shaks = sales.get('shaks_team_spots', {})
        self.shaks_base = shaks.get('base') or 1530.0
        self.shaks_spots = {}
        for sp in shaks.get('spots', []):
            self.shaks_spots.setdefault(fold(sp['team_label']), []).append(sp)

    # ------------------------------------------------------------------ doc
    def default_doc(self, name='Break 2025-26', empty=False):
        return {
            'name': name,
            'lines': [] if empty else copy.deepcopy(self.cat['default_break']),
            'sources': [s['id'] for s in self.sales_doc['sources']],
            'sources_off': [],
            'mode': 'pdd',          # 'pdd' = départ 1 € (enchère) | 'fixe' = prix fixe par spot
            'start_price': 1.0,
            'threshold': DEFAULT_THRESHOLD,
            'no_mult_below': DEFAULT_NO_MULT_BELOW,   # prix vendus <= ce seuil: pas de multiplicateur (0 = proportionnel)
            'set_types': {},        # "produit|set" -> type
            'players': {},          # clé -> {'spot': 'joueur'|'equipe'|'exclu', 'price': nombre}
            'teams': {},            # équipe -> {'price': nombre}
            'groups': {},           # id -> {'name': texte, 'price': nombre}: spots libres (joueurs de n'importe quelle équipe)
            'name_format': dict(NAME_FORMAT_DEFAULT),
            'export_sort': copy.deepcopy(EXPORT_SORT_DEFAULT),
        }

    def seasons(self, lines) -> set:
        """Saisons des produits du break: un id importé commence par son millésime (2026-27-...), les produits intégrés sont ceux du catalogue."""
        out = set()
        for ln in lines:
            m = re.match(r'(\d{4}-\d{2})-', ln.get('product') or '')
            out.add(m.group(1) if m else self.cat['season'])
        return out or {self.cat['season']}

    def applicable_sources(self, doc: dict) -> list:
        """Sources de ventes de la saison du break (un break 2026-27 ne se price pas sur des PYP 2025-26; les mixtes de saisons restent possibles)."""
        seasons = self.seasons(doc['lines'])
        return [s['id'] for s in self.sales_doc['sources'] if s.get('season', self.cat['season']) in seasons]

    def normalize(self, doc: dict) -> dict:
        """Complète un document ancien avec les clés ajoutées depuis (groupes, format du nom)."""
        base = self.default_doc(doc.get('name', ''))
        out = {**{k: v for k, v in base.items() if k != 'lines'}, **doc}
        out['name_format'] = name_format(doc)
        out['export_sort'] = export_sort(doc)
        # joueur fusionné depuis (alias): son choix de spot / prix passe sur la clé conservée, sans écraser un choix déjà fait dessus
        players = dict(out.get('players') or {})
        for old in [k for k in players if k in ALIASES and ALIASES[k] != k]:
            ov = players.pop(old)
            players.setdefault(ALIASES[old], ov)
        out['players'] = players
        if 'sources_off' not in doc:   # anciens projets: seules les sources de l'époque (déjà connues) décochées restent décochées
            known = [s['id'] for s in self.sales_doc['sources'] if s.get('season', '2025-26') == '2025-26']
            out['sources_off'] = [x for x in known if x not in (doc.get('sources') or [])]
        return out

    # ----------------------------------------------------------------- statut des sets
    def _break_formats(self, lines):
        fm = defaultdict(set)
        for ln in lines:
            if (ln.get('qty') or 0) > 0:
                fm[ln['product']].add(ln['format'])
        return fm

    def set_status(self, product, set_name, formats):
        """oui / non / sans_cote / hors_break"""
        if product not in formats:
            return 'hors_break'
        if product == 'underwraps':
            return 'oui'
        groups = self.sets[(product, set_name)]['groups']
        if groups is None:
            return 'sans_cote'
        return 'oui' if set(groups) & formats[product] else 'non'

    def break_value(self, lines):
        return sum((ln.get('qty') or 0) * (ln.get('unit_price') or 0) for ln in lines)

    # ------------------------------------------------------------------ vue
    def view(self, doc: dict) -> dict:
        lines = doc['lines']
        value = self.break_value(lines) or 1.0
        formats = self._break_formats(lines)
        short = {p: v['short'] for p, v in self.cat['products'].items()}
        has_ball = 'underwraps' in formats

        # statut + type de chaque set pour ce break
        set_info = {}
        for (p, st), s in self.sets.items():
            typ = doc['set_types'].get(f'{p}|{st}') or s['type']
            set_info[(p, st)] = (self.set_status(p, st, formats), typ)

        off = set(doc.get('sources_off') or [])
        applicable = self.applicable_sources(doc)
        included = [s for s in applicable if s not in off]
        nmb = doc.get('no_mult_below', DEFAULT_NO_MULT_BELOW)
        rows = []
        for k, pl in self.cat['players'].items():
            c = Counter()
            sans_cote = 0
            debut = 0
            par_produit = Counter()
            for p, st in self.cards_by_player.get(k, ()):
                status, typ = set_info[(p, st)]
                if status == 'oui':
                    c['total'] += 1
                    c[typ] += 1
                    if (p, st) in DEBUT_SETS:
                        debut += 1
                    par_produit[short[p]] += 1
                elif status == 'sans_cote':
                    sans_cote += 1
            ballon = pl['ballon'] if (has_ball and pl['ballon'] and pl['ballon']['type']) else None

            # ventes -> prix ramenés à la valeur du break
            pts = [(scale_price(s['p'], value / self.sources[s['s']]['base'], nmb), s['p'], s['s'], self.sources[s['s']]['kind'], s['l'])
                   for s in (self.by_player_sales.get(k, ()) if pl.get('sales_ok', True) else ()) if s['s'] in included]
            norm = [x[0] for x in pts]
            pyp = [x[0] for x in pts if x[3] == 'pyp']
            prix = {
                'n': len(norm), 'n_pyp': len(pyp), 'n_mixtes': len(norm) - len(pyp),
                'median': _med(norm), 'mean': round(statistics.mean(norm), 1) if norm else None,
                'min': round(min(norm), 1) if norm else None, 'max': round(max(norm), 1) if norm else None,
                'median_pyp': _med(pyp), 'sources': sorted({x[2] for x in pts}),
            }
            rows.append({
                'key': k, 'name': pl['name'], 'team': pl['team'], 'rookie': pl['rookie'], 'legende': bool(pl.get('legende')), 'sales_ok': pl.get('sales_ok', True),
                'cartes': c['total'], 'base': c['base'], 'insert': c['insert'], 'case_hit': c['case_hit'],
                'auto': c['auto'], 'memo': c['memo'], 'auto_memo': c['auto_memo'],
                'sans_cote': sans_cote,
                'debut': debut, 'debut_only': debut > 0 and debut == c['total'] and sans_cote == 0 and not (has_ball and pl['ballon'] and pl['ballon']['type']),
                'par_produit': dict(par_produit),
                'ballon': ballon['type'] if ballon else None, 'ballon_detail': ballon['detail'] if ballon else '',
                'prix': prix,
            })

        self._indicatif(rows, value)
        threshold = doc.get('threshold', DEFAULT_THRESHOLD)
        fmt = name_format(doc)
        groups_doc = doc.get('groups', {})
        for r in rows:
            ov = doc['players'].get(r['key'], {})
            has_content = r['cartes'] + r['sans_cote'] > 0 or r['ballon']
            if not has_content:
                default = 'exclu'
            elif not r['team']:
                default = 'a_classer'
            elif (r['indicatif'] or 0) >= threshold:
                default = 'joueur'
            else:
                default = 'equipe'
            r['spot_default'] = default
            spot = ov.get('spot') or default
            if spot.startswith('groupe:') and spot[7:] not in groups_doc:
                spot = default  # groupe supprimé: retour au choix par défaut
            r['spot'] = spot
            r['price'] = ov.get('price')
            r['spot_name'] = self.player_spot_name(r, fmt)

        teams = self._teams(doc, rows, formats, value, fmt)
        groups = self._groups(doc, rows, fmt)
        mode = doc.get('mode', 'pdd')
        spots_j = [r for r in rows if r['spot'] == 'joueur']
        spots_t = [t for t in teams if t['n_grouped'] > 0]
        spots_g = [g for g in groups if g['n'] > 0]
        fixed_total = sum((r['price'] or 0) for r in spots_j) + sum((t['price'] or 0) for t in spots_t) + sum((g['price'] or 0) for g in spots_g)
        indic_total = sum((r['indicatif'] or 0) for r in rows if r['spot'] in ('joueur', 'equipe') or r['spot'].startswith('groupe:'))
        return {
            'name': doc.get('name', ''),
            'break_value': round(value, 2),
            'formats': {p: sorted(f) for p, f in formats.items()},
            'has_sales': any(r['sales_ok'] for r in rows),
            'mode': mode, 'start_price': doc.get('start_price', 1.0), 'threshold': threshold, 'no_mult_below': nmb, 'export_sort': export_sort(doc),
            'sources': [{'id': s['id'], 'name': s['name'], 'kind': s['kind'], 'composition': s['composition'],
                         'base': s['base'], 'n': s['n'], 'season': s.get('season'), 'included': s['id'] in included} for s in self.sales_doc['sources'] if s['id'] in applicable],
            'players': rows,
            'teams': teams,
            'groups': groups,
            'totals': {
                'spots_joueurs': len(spots_j), 'spots_equipes': len(spots_t), 'spots_groupes': len(spots_g),
                'spots': len(spots_j) + len(spots_t) + len(spots_g),
                'indicatif_total': round(indic_total, 1), 'ratio_indicatif': round(indic_total / value, 2),
                'fixed_total': round(fixed_total, 1), 'ratio_fixe': round(fixed_total / value, 2),
                'sans_prix': sum(1 for r in spots_j if not r['price']) + sum(1 for t in spots_t if not t['price']) + sum(1 for g in spots_g if not g['price']),
                'a_classer': sum(1 for r in rows if r['spot'] == 'a_classer'),
            },
        }

    # --------------------------------------------------------------- prix indicatif
    def _indicatif(self, rows, value=1.0):
        for r in rows:
            r['_x'] = r['cartes'] + r['sans_cote']
        ref = [r for r in rows if r['prix']['n'] >= 1]
        total_w = sum(self._weight(r) for r in rows) or 1.0
        for r in rows:
            n = r['prix']['n']
            if n >= 3:
                r['indicatif'], r['fiabilite'] = r['prix']['median'], 'vendu'
            elif n >= 1:
                r['indicatif'], r['fiabilite'] = r['prix']['median'], 'peu'
            elif ref and r['sales_ok']:
                near = sorted(ref, key=lambda q: (abs(q['_x'] - r['_x']), q['name']))[:NEIGHBORS]
                r['indicatif'] = _med([q['prix']['median'] for q in near])
                r['fiabilite'] = 'estime'
            else:
                share = self._weight(r) / total_w
                r['indicatif'] = round(max(1.0, value * math.exp(MODEL_A) * share ** MODEL_B), 1) if share > 0 else 1.0
                r['fiabilite'] = 'modele'
        for r in rows:
            r.pop('_x', None)

    @staticmethod
    def _weight(r):
        return sum(w * r[t] for t, w in MODEL_WEIGHTS.items())

    # -------------------------------------------------------------------- noms
    @staticmethod
    def _content_parts(fmt, *, auto, auto_memo, memo, case_hit, insert, base, ballon, cartes):
        parts = []
        if fmt['auto'] and auto: parts.append(f"{auto}xAuto")
        if fmt['auto_memo'] and auto_memo: parts.append(f"{auto_memo}xAutoRelic")
        if fmt['memo'] and memo: parts.append(f"{memo}xRelic")
        if fmt['case_hit'] and case_hit: parts.append(f"{case_hit}xCaseHit")
        if fmt['insert'] and insert: parts.append(f"{insert}xInsert")
        if fmt['base'] and base: parts.append('Base')
        if fmt['cartes'] and cartes: parts.append(f"{cartes}xCartes")
        if fmt['ballon'] and ballon == 'nominatif': parts.append('Ballon')
        elif fmt['ballon'] and ballon == 'duo': parts.append('BallonDuo')
        return parts

    @staticmethod
    def player_spot_name(r, fmt=None):
        fmt = fmt or NAME_FORMAT_DEFAULT
        parts = Engine._content_parts(fmt, auto=r['auto'], auto_memo=r['auto_memo'], memo=r['memo'], case_hit=r['case_hit'],
                                      insert=r['insert'], base=r['base'], ballon=r['ballon'], cartes=r['cartes'])
        segs = [r['name'] + (' RC' if fmt['rc'] and r['rookie'] else '')]
        if fmt['team'] != 'none' and r['team']:
            segs.append(short_team(r['team']) if fmt['team'] == 'short' else r['team'])
        if parts:
            segs.append(' '.join(parts))
        return ' - '.join(segs)

    @staticmethod
    def _aggregate_name(head, fmt, members, ballon_team=False):
        parts = []
        autos = sum(r['auto'] + r['auto_memo'] for r in members)
        case_hits = sum(r['case_hit'] for r in members)
        inserts = sum(r['insert'] for r in members)
        cartes = sum(r['cartes'] for r in members)
        if fmt['agg_auto'] and autos: parts.append(f"{autos}xAuto")
        if fmt['agg_case_hit'] and case_hits: parts.append(f"{case_hits}xCaseHit")
        if fmt['agg_insert'] and inserts: parts.append(f"{inserts}xInsert")
        if fmt['agg_cartes'] and cartes: parts.append(f"{cartes}xCartes")
        name = head + (' - ' + ' '.join(parts) if parts else '')
        if ballon_team and fmt['agg_ballon']:
            name += ' + Ballon équipe'
        return name

    # ------------------------------------------------------------------ équipes
    def _teams(self, doc, rows, formats, value, fmt):
        has_ball = 'underwraps' in formats
        out = []
        team_cards = Counter()
        for team, p, st in self.cat['team_cards']:
            if self.set_status(p, st, formats) == 'oui':
                team_cards[team] += 1
        for team in self.cat['teams']:
            members = [r for r in rows if r['team'] == team]
            grouped = [r for r in members if r['spot'] == 'equipe']
            individual = [r for r in members if r['spot'] == 'joueur']
            autos = sum(r['auto'] + r['auto_memo'] for r in grouped)
            case_hits = sum(r['case_hit'] for r in grouped)
            lots = self.cat['team_lots'].get(team, []) if has_ball else []
            whole = len(grouped) > 0 and not any(r['spot'] == 'joueur' or r['spot'].startswith('groupe:') for r in members)
            label = 'équipe entière' if whole else "reste de l'équipe"
            tname = short_team(team) if fmt['team'] == 'short' else team
            head = f"{tname} ({label})" if fmt['agg_label'] else tname
            name = self._aggregate_name(head, fmt, grouped, ballon_team=bool(lots))
            ref = self.shaks_spots.get(fold(team))
            out.append({
                'team': team, 'whole': whole, 'n_players': len(members), 'n_individual': len(individual), 'n_grouped': len(grouped),
                'cartes': sum(r['cartes'] for r in grouped), 'autos': autos, 'case_hits': case_hits,
                'indicatif': round(sum((r['indicatif'] or 0) for r in grouped), 1),
                'team_cards': team_cards.get(team, 0), 'lots_ballon': lots,
                'shaks_ref': ({'spot': ref[0]['spot'], 'prix': ref[0]['p'], 'normalise': round(ref[0]['p'] * value / self.shaks_base, 1)} if ref else None),
                'price': (doc['teams'].get(team) or {}).get('price'),
                'spot_name': name,
                'description': 'Joueurs: ' + ', '.join(r['name'] for r in sorted(grouped, key=lambda q: -(q['indicatif'] or 0))),
            })
        return out

    # ------------------------------------------------------------------ groupes libres
    def _groups(self, doc, rows, fmt):
        out = []
        for gid, g in (doc.get('groups') or {}).items():
            members = sorted((r for r in rows if r['spot'] == f'groupe:{gid}'), key=lambda q: -(q['indicatif'] or 0))
            autos = sum(r['auto'] + r['auto_memo'] for r in members)
            case_hits = sum(r['case_hit'] for r in members)
            name = self._aggregate_name(g['name'], fmt, members)
            out.append({
                'id': gid, 'name': g['name'], 'n': len(members), 'cartes': sum(r['cartes'] for r in members),
                'autos': autos, 'case_hits': case_hits, 'indicatif': round(sum((r['indicatif'] or 0) for r in members), 1),
                'teams': sorted({r['team'] for r in members if r['team']}),
                'price': g.get('price'), 'spot_name': name,
                'description': 'Joueurs: ' + ', '.join(r['name'] for r in members),
                'members': [r['key'] for r in members],
            })
        return out

    # ------------------------------------------------------------------- détail
    def player_detail(self, doc, key):
        if key not in self.cat['players']:
            return None
        formats = self._break_formats(doc['lines'])
        value = self.break_value(doc['lines']) or 1.0
        cards = Counter()
        for p, st in self.cards_by_player.get(key, ()):
            cards[(p, st)] += 1
        out_cards = []
        for (p, st), n in sorted(cards.items()):
            typ = doc['set_types'].get(f'{p}|{st}') or self.sets[(p, st)]['type']
            out_cards.append({'product': self.cat['products'][p]['label'], 'set': st, 'n': n, 'type': typ,
                              'status': self.set_status(p, st, formats), 'groups': self.sets[(p, st)]['groups']})
        included_ids = set(self.applicable_sources(doc)) - set(doc.get('sources_off') or [])
        sales = [{'source': self.sources[s['s']]['name'], 'kind': self.sources[s['s']]['kind'], 'label': s['l'], 'price': s['p'],
                  'normalise': round(scale_price(s['p'], value / self.sources[s['s']]['base'], doc.get('no_mult_below', DEFAULT_NO_MULT_BELOW)), 1), 'included': s['s'] in included_ids}
                 for s in self.by_player_sales.get(key, ())]
        return {'key': key, 'name': self.cat['players'][key]['name'], 'cards': out_cards, 'sales': sales}

    # ------------------------------------------------------------ pré-remplissage
    def prefill(self, doc, coef=1.0, step=1.0, only_missing=True, scope='tout', basis='indicatif'):
        """Prix fixes = prix de base × coef arrondi au pas; ne touche que les spots actifs.

        scope: 'joueurs' | 'equipes' (spots équipe + groupes) | 'tout'.
        basis (équipes): 'indicatif' = somme des prix indicatifs des joueurs regroupés; 'shaks' = repère Shaks d'une équipe ENTIÈRE
        ramené à ton break (repli sur l'indicatif quand l'équipe n'est pas entière ou sans repère).
        """
        view = self.view(doc)
        new = copy.deepcopy(doc)

        def snap(x):
            v = round((x or 0) * coef / step) * step
            return max(step, round(v, 2))

        if scope in ('joueurs', 'tout'):
            for r in view['players']:
                if r['spot'] == 'joueur' and (not only_missing or not r['price']):
                    new['players'].setdefault(r['key'], {})['price'] = snap(r['indicatif'])
        if scope in ('equipes', 'tout'):
            for t in view['teams']:
                if t['n_grouped'] > 0 and (not only_missing or not t['price']):
                    base = t['shaks_ref']['normalise'] if basis == 'shaks' and t['whole'] and t['shaks_ref'] else t['indicatif']
                    new['teams'].setdefault(t['team'], {})['price'] = snap(base)
            for g in view['groups']:
                if g['n'] > 0 and (not only_missing or not g['price']):
                    new['groups'][g['id']]['price'] = snap(g['indicatif'])
        return new
