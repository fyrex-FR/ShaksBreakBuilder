"""Registre des produits: les 7 produits NBA 25-26 intégrés (data/catalog.json) + n'importe quelle checklist CardVaults importée à la demande.

Un projet n'utilise que les produits de ses lignes: `engine_for(doc)` fusionne ces produits en un catalogue et construit le moteur de calcul
(mis en cache). Les paquets importés sont des fichiers JSON dans `<dossier de la base>/bundles/`, donc conservés avec les projets.
"""
import json
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path

from . import importer
from .compute import Engine
from .legends import legend_keys

SLUG = re.compile(r'[a-z0-9][a-z0-9-]{3,120}')
INDEX_TTL = 300   # la liste des checklists change quand on en importe une dans CardVaults: cache court, et contourné à l'ouverture du sélecteur (fresh)
NO_TEAM = 'Sans équipe'   # sujets sans équipe (ex. célébrités d'un Allen & Ginter): regroupés dans un spot « équipe » plutôt que laissés à classer


class Registry:
    def __init__(self, base_catalog: dict, sales: dict, bundle_dir: Path, fetch=importer.call):
        self.base, self.sales, self.dir, self.fetch = base_catalog, sales, Path(bundle_dir), fetch
        self._bundles: dict[str, tuple[float, dict]] = {}
        self._engines: OrderedDict = OrderedDict()
        self._index: dict[str, tuple[float, dict]] = {}
        self._lock = threading.RLock()
        self._legends = None
        for p in self.base['products'].values():
            p.setdefault('sport', 'nba')
            p.setdefault('year', self.base['season'])

    # ------------------------------------------------------------- paquets importés
    def bundles(self) -> dict[str, dict]:
        with self._lock:
            files = {f.stem: f for f in self.dir.glob('*.json')} if self.dir.exists() else {}
            for pid in list(self._bundles):
                if pid not in files:
                    del self._bundles[pid]
            for pid, f in files.items():
                mt = f.stat().st_mtime
                if pid not in self._bundles or self._bundles[pid][0] != mt:
                    try:
                        self._bundles[pid] = (mt, json.loads(f.read_text()))
                    except (OSError, ValueError):
                        self._bundles.pop(pid, None)
            return {pid: b for pid, (_, b) in self._bundles.items()}

    def _versions(self, ids):
        self.bundles()
        return tuple((i, self._bundles[i][0]) for i in sorted(ids) if i in self._bundles)

    # ------------------------------------------------------------------ catalogue
    def products(self) -> dict:
        out = dict(self.base['products'])
        for pid, b in self.bundles().items():
            out[pid] = {'label': b['label'], 'short': b['short'], 'has_odds': b['has_odds'], 'formats': b['formats'], 'sport': b['sport'],
                        'year': b['year'], 'checklist': b['checklist']}
        # codes courts uniques (les compteurs « par produit » sont indexés dessus)
        seen = {}
        for pid, p in out.items():
            s = p['short']
            while s in seen and seen[s] != pid:
                s += '2'
            seen[s] = pid
            p['short'] = s
        return out

    def sets(self) -> list[dict]:
        sets = list(self.base['sets'])
        for pid, b in self.bundles().items():
            sets += [{'product': pid, **s} for s in b['sets']]
        return sets

    def all_players(self) -> set[str]:
        keys = set(self.base['players'])
        for b in self.bundles().values():
            keys |= set(b['players'])
        return keys

    def all_teams(self) -> set[str]:
        teams = set(self.base['teams'])
        for b in self.bundles().values():
            teams |= set(b['teams'])
        return teams

    # --------------------------------------------------------------------- moteur
    def engine_for(self, doc: dict) -> Engine:
        ids = {ln['product'] for ln in doc.get('lines', [])}
        # break 100 % produits NBA 25-26 intégrés: catalogue complet, exactement comme avant l'import à la demande (aucune ligne d'écart)
        legacy = bool(ids) and ids <= set(self.base['products'])
        key = ('base',) if legacy else (frozenset(ids), self._versions(ids))
        with self._lock:
            if key in self._engines:
                self._engines.move_to_end(key)
                return self._engines[key]
            eng = Engine(self.base if legacy else self.merge(ids), self.sales)
            self._engines[key] = eng
            while len(self._engines) > 12:
                self._engines.popitem(last=False)
            return eng

    def merge(self, ids) -> dict:
        base, bundles = self.base, self.bundles()
        use_base = {p for p in ids if p in base['products']}
        use_new = {p: bundles[p] for p in ids if p in bundles}
        products = {p: v for p, v in self.products().items() if p in use_base or p in use_new}
        cards = [c for c in base['cards'] if c[1] in use_base]
        team_cards = [t for t in base['team_cards'] if t[1] in use_base]
        sets = [s for s in base['sets'] if s['product'] in use_base]
        keys = {c[0] for c in cards}
        if 'underwraps' in use_base:   # les ballons ne sont pas dans la liste des cartes: un joueur peut n'avoir qu'un ballon
            keys |= {k for k, pl in base['players'].items() if pl.get('ballon')}
        players = {k: dict(pl, sales_ok=True) for k, pl in base['players'].items() if k in keys}   # ordre du catalogue conservé
        teams = {pl['team'] for pl in players.values() if pl['team']} | {t[0] for t in team_cards}
        if self._legends is None:
            self._legends = legend_keys()
        for pid, b in use_new.items():
            sets += [{'product': pid, **s} for s in b['sets']]
            for k, name, team, rookie in ((k, p['name'], p['team'], p['rookie']) for k, p in b['players'].items()):
                pl = players.get(k)
                if pl is None:
                    players[k] = {'name': name, 'team': team or NO_TEAM, 'rookie': rookie, 'ballon': None, 'legende': b['sport'] == 'nba' and k in self._legends,
                                  'sales_ok': b['sport'] == 'nba'}
                else:
                    pl['rookie'] = pl['rookie'] or rookie
                    pl['team'] = pl['team'] or team
            cards += [[k, pid, st, dual] for k, st, dual, _score in b['cards']]
            team_cards += [[t, pid, st] for t, st in b['team_cards']]
            teams |= set(b['teams'])
        teams |= {pl['team'] for pl in players.values() if pl['team']}
        return {'version': base['version'], 'season': base['season'], 'name_warnings': [], 'products': products, 'sets': sets, 'players': players,
                'cards': cards, 'team_cards': team_cards, 'team_lots': {t: v for t, v in base['team_lots'].items() if t in teams},
                'teams': sorted(teams), 'default_break': base['default_break']}

    # ------------------------------------------------------- index CardVaults + import
    def sports(self) -> list[dict]:
        hit = self._index.get('_sports')
        if hit and time.time() - hit[0] < INDEX_TTL:
            return hit[1]
        out = [s for s in self.fetch('/sports') if s['key'] not in ('all', 'multisport')]
        self._index['_sports'] = (time.time(), out)
        return out

    def _checklists(self, sport, fresh=False):
        hit = self._index.get(sport)
        if hit and not fresh and time.time() - hit[0] < INDEX_TTL:
            return hit[1]
        data = self.fetch(f'/sports/{sport}/checklists')
        self._index[sport] = (time.time(), data)
        return data

    def sport_products(self, sport: str, fresh: bool = False) -> list[dict]:
        if sport not in {s['key'] for s in self.sports()}:
            raise KeyError(sport)
        data = self._checklists(sport, fresh)
        try:
            odds = set(self.fetch(f'/odds/{sport}').get('checklist_ids', []))
        except Exception:
            odds = set()
        builtin = {p['checklist']: pid for pid, p in self.base['products'].items() if p.get('checklist')}
        imported = self.bundles()
        out = []
        for c in data['checklists']:
            cid = c['checklist_id']
            pid = builtin.get(cid) or (cid if cid in imported else None)
            out.append({'id': cid, 'product': pid, 'label': importer.clean_label(c.get('display_name')) or cid, 'year': c.get('year') or '', 'cards': c.get('rows') or 0,
                        'has_odds': cid in odds, 'imported': pid is not None, 'builtin': cid in builtin})
        out.sort(key=lambda x: (x['year'], x['label']), reverse=True)
        return out

    def import_product(self, sport: str, checklist_id: str) -> str:
        """Importe une checklist CardVaults (lecture seule) et la range dans les paquets. Retourne l'id de produit."""
        if not SLUG.fullmatch(checklist_id):
            raise ValueError('identifiant de checklist invalide')
        for pid, p in self.base['products'].items():
            if p.get('checklist') == checklist_id:
                return pid
        data = self._checklists(sport)
        meta = next((c for c in data['checklists'] if c['checklist_id'] == checklist_id), None)
        if not meta:
            raise KeyError(checklist_id)
        bundle = importer.build_bundle(sport, checklist_id, meta, data['master_key'], self.fetch)
        bundle['short'] = importer.short_label(bundle['label'])
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / f'.{checklist_id}.tmp'
        tmp.write_text(json.dumps(bundle, ensure_ascii=False, separators=(',', ':')))
        tmp.replace(self.dir / f'{checklist_id}.json')
        self.bundles()
        return checklist_id
