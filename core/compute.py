"""Calcul de la vue d'un projet de break: cartes par joueur, prix vendus ramenés à la valeur du break, spots.

Fonctions pures: Engine(catalog, sales).view(doc) ne touche ni réseau ni base. Le « doc » est l'état modifiable
par l'utilisatrice (composition, sources de prix, mode, choix de spot, prix fixes).
"""
import copy
import statistics
from collections import Counter, defaultdict

from .names import fold

TYPES = ['base', 'insert', 'case_hit', 'auto', 'memo', 'auto_memo']
SPOTS = ('joueur', 'equipe', 'exclu')
DEFAULT_THRESHOLD = 12.0
NEIGHBORS = 15
NAME_MAX = 100
DESC_MAX = 600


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
    def default_doc(self, name='Break 2025-26'):
        return {
            'name': name,
            'lines': copy.deepcopy(self.cat['default_break']),
            'sources': [s['id'] for s in self.sales_doc['sources']],
            'mode': 'pdd',          # 'pdd' = départ 1 € (enchère) | 'fixe' = prix fixe par spot
            'start_price': 1.0,
            'threshold': DEFAULT_THRESHOLD,
            'set_types': {},        # "produit|set" -> type
            'players': {},          # clé -> {'spot': 'joueur'|'equipe'|'exclu', 'price': nombre}
            'teams': {},            # équipe -> {'price': nombre}
            'groups': {},           # id -> {'name': texte, 'price': nombre}: spots libres (joueurs de n'importe quelle équipe)
        }

    # ----------------------------------------------------------------- statut des sets
    def _break_formats(self, lines):
        fm = defaultdict(set)
        for ln in lines:
            if (ln.get('qty') or 0) > 0:
                fm[ln['product']].add(ln['format'])
        return fm

    def set_status(self, product, set_name, formats):
        """oui / non / sans_cote / non_cote / hors_break"""
        if product not in formats:
            return 'hors_break'
        if product == 'underwraps':
            return 'oui'
        if not self.cat['products'][product]['has_odds']:
            return 'non_cote'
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

        included = [s for s in doc['sources'] if s in self.sources]
        rows = []
        for k, pl in self.cat['players'].items():
            c = Counter()
            sans_cote = 0
            nc = Counter()
            par_produit = Counter()
            for p, st in self.cards_by_player.get(k, ()):
                status, typ = set_info[(p, st)]
                if status == 'oui':
                    c['total'] += 1
                    c[typ] += 1
                    par_produit[short[p]] += 1
                elif status == 'sans_cote':
                    sans_cote += 1
                elif status == 'non_cote':
                    nc['total'] += 1
                    if typ in ('auto', 'auto_memo'):
                        nc['auto'] += 1
                    if typ == 'case_hit':
                        nc['case_hit'] += 1
            ballon = pl['ballon'] if (has_ball and pl['ballon'] and pl['ballon']['type']) else None

            # ventes -> prix ramenés à la valeur du break
            pts = [(s['p'] * value / self.sources[s['s']]['base'], s['p'], s['s'], self.sources[s['s']]['kind'], s['l'])
                   for s in self.by_player_sales.get(k, ()) if s['s'] in included]
            norm = [x[0] for x in pts]
            pyp = [x[0] for x in pts if x[3] == 'pyp']
            prix = {
                'n': len(norm), 'n_pyp': len(pyp), 'n_mixtes': len(norm) - len(pyp),
                'median': _med(norm), 'mean': round(statistics.mean(norm), 1) if norm else None,
                'min': round(min(norm), 1) if norm else None, 'max': round(max(norm), 1) if norm else None,
                'median_pyp': _med(pyp), 'sources': sorted({x[2] for x in pts}),
            }
            rows.append({
                'key': k, 'name': pl['name'], 'team': pl['team'], 'rookie': pl['rookie'],
                'cartes': c['total'], 'base': c['base'], 'insert': c['insert'], 'case_hit': c['case_hit'],
                'auto': c['auto'], 'memo': c['memo'], 'auto_memo': c['auto_memo'],
                'sans_cote': sans_cote, 'nc_total': nc['total'], 'nc_auto': nc['auto'], 'nc_case_hit': nc['case_hit'],
                'par_produit': dict(par_produit),
                'ballon': ballon['type'] if ballon else None, 'ballon_detail': ballon['detail'] if ballon else '',
                'prix': prix,
            })

        self._indicatif(rows)
        threshold = doc.get('threshold', DEFAULT_THRESHOLD)
        groups_doc = doc.get('groups', {})
        for r in rows:
            ov = doc['players'].get(r['key'], {})
            has_content = r['cartes'] + r['nc_total'] + r['sans_cote'] > 0 or r['ballon']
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
            r['spot_name'] = self.player_spot_name(r)

        teams = self._teams(doc, rows, formats, value)
        groups = self._groups(doc, rows)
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
            'mode': mode, 'start_price': doc.get('start_price', 1.0), 'threshold': threshold,
            'sources': [{'id': s['id'], 'name': s['name'], 'kind': s['kind'], 'composition': s['composition'],
                         'base': s['base'], 'n': s['n'], 'included': s['id'] in included} for s in self.sales_doc['sources']],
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
    def _indicatif(self, rows):
        for r in rows:
            r['_x'] = r['cartes'] + r['nc_total'] + r['sans_cote']
        ref = [r for r in rows if r['prix']['n'] >= 1]
        for r in rows:
            n = r['prix']['n']
            if n >= 3:
                r['indicatif'], r['fiabilite'] = r['prix']['median'], 'vendu'
            elif n >= 1:
                r['indicatif'], r['fiabilite'] = r['prix']['median'], 'peu'
            else:
                near = sorted(ref, key=lambda q: (abs(q['_x'] - r['_x']), q['name']))[:NEIGHBORS]
                r['indicatif'] = _med([q['prix']['median'] for q in near])
                r['fiabilite'] = 'estime'
        for r in rows:
            r.pop('_x', None)

    # -------------------------------------------------------------------- noms
    @staticmethod
    def player_spot_name(r):
        parts = []
        if r['auto']: parts.append(f"{r['auto']}xAuto")
        if r['auto_memo']: parts.append(f"{r['auto_memo']}xAutoRelic")
        if r['memo']: parts.append(f"{r['memo']}xRelic")
        if r['case_hit']: parts.append(f"{r['case_hit']}xCaseHit")
        if r['insert']: parts.append(f"{r['insert']}xInsert")
        if r['base']: parts.append('Base')
        if r['ballon'] == 'nominatif': parts.append('Ballon')
        elif r['ballon'] == 'duo': parts.append('BallonDuo')
        rc = ' RC' if r['rookie'] else ''
        return f"{r['name']}{rc} - {r['team']} - " + ' '.join(parts)

    # ------------------------------------------------------------------ équipes
    def _teams(self, doc, rows, formats, value):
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
            name = f"{team} ({label}) - {autos}xAuto" + (f" {case_hits}xCaseHit" if case_hits else '') + (' + Ballon équipe' if lots else '')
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
    def _groups(self, doc, rows):
        out = []
        for gid, g in (doc.get('groups') or {}).items():
            members = sorted((r for r in rows if r['spot'] == f'groupe:{gid}'), key=lambda q: -(q['indicatif'] or 0))
            autos = sum(r['auto'] + r['auto_memo'] for r in members)
            case_hits = sum(r['case_hit'] for r in members)
            name = f"{g['name']} - {autos}xAuto" + (f" {case_hits}xCaseHit" if case_hits else '')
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
        sales = [{'source': self.sources[s['s']]['name'], 'kind': self.sources[s['s']]['kind'], 'label': s['l'], 'price': s['p'],
                  'normalise': round(s['p'] * value / self.sources[s['s']]['base'], 1), 'included': s['s'] in doc['sources']}
                 for s in self.by_player_sales.get(key, ())]
        return {'key': key, 'name': self.cat['players'][key]['name'], 'cards': out_cards, 'sales': sales}

    # ------------------------------------------------------------ pré-remplissage
    def prefill(self, doc, coef=1.0, step=1.0, only_missing=True):
        """Prix fixes = prix indicatif × coef arrondi au pas; ne touche que les spots actifs."""
        view = self.view(doc)
        new = copy.deepcopy(doc)

        def snap(x):
            v = round((x or 0) * coef / step) * step
            return max(step, round(v, 2))

        for r in view['players']:
            if r['spot'] == 'joueur' and (not only_missing or not r['price']):
                new['players'].setdefault(r['key'], {})['price'] = snap(r['indicatif'])
        for t in view['teams']:
            if t['n_grouped'] > 0 and (not only_missing or not t['price']):
                new['teams'].setdefault(t['team'], {})['price'] = snap(t['indicatif'])
        for g in view['groups']:
            if g['n'] > 0 and (not only_missing or not g['price']):
                new['groups'][g['id']]['price'] = snap(g['indicatif'])
        return new
