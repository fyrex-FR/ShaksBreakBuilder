"""Export Whatnot: CSV « Spot Name, Price, Description » + contrôles avant import."""
import csv
import io

from .compute import DESC_MAX, NAME_MAX, PINS, TIER_LABELS, TIERS


def player_tier(r: dict, cfg: dict) -> str:
    """Catégorie d'un spot joueur pour l'ordre de passage (hors correction manuelle)."""
    v = r['indicatif'] or 0
    if r.get('legende'):
        return 'legende'
    if v >= cfg['star_min'] or (r['rookie'] and v >= cfg['rc_min']):
        return 'star'
    if v >= cfg['big_min'] and not r['rookie']:
        return 'gros'
    if r['rookie']:
        return 'rc'
    return 'petit'


def build_spots(view: dict) -> list[dict]:
    """Spots à exporter dans l'ordre de passage choisi (par défaut: petits, légendes, RC, gros joueurs, stars)."""
    mode = view['mode']
    cfg = view['export_sort']
    spots = []
    for r in view['players']:
        if r['spot'] == 'joueur':
            auto = player_tier(r, cfg)
            spots.append({'kind': 'joueur', 'key': r['key'], 'name': r['spot_name'], 'description': '', 'team': r['team'],
                          'price': r['price'] if mode == 'fixe' else view['start_price'], 'tier_auto': auto,
                          'rank': r['indicatif'] or 0, 'missing_price': mode == 'fixe' and not r['price']})
    for t in view['teams']:
        if t['n_grouped'] > 0:
            merged = cfg['team_spot'] != 'part'
            spots.append({'kind': 'equipe', 'key': t['team'], 'name': t['spot_name'], 'description': t['description'], 'team': t['team'],
                          'price': t['price'] if mode == 'fixe' else view['start_price'], 'tier_auto': 'petit' if merged else 'equipe',
                          'rank': t['indicatif'], 'missing_price': mode == 'fixe' and not t['price']})
    for g in view['groups']:
        if g['n'] > 0:
            spots.append({'kind': 'groupe', 'key': g['id'], 'name': g['spot_name'], 'description': g['description'], 'team': '',
                          'price': g['price'] if mode == 'fixe' else view['start_price'], 'tier_auto': 'groupe',
                          'rank': g['indicatif'], 'missing_price': mode == 'fixe' and not g['price']})
    prefix = {'joueur': 'j', 'equipe': 'e', 'groupe': 'g'}
    for sp in spots:
        sp['ov_key'] = f"{prefix[sp['kind']]}:{sp['key']}"
        forced = cfg['overrides'].get(sp['ov_key'])
        sp['tier'] = forced if forced in TIERS and (forced != 'equipe' or cfg['team_spot'] == 'part') else sp['tier_auto']
        sp['tier_forced'] = sp['tier'] != sp['tier_auto']
        pin = (cfg.get('pins') or {}).get(sp['ov_key'])
        sp['pin'] = pin if pin in PINS else None
    pin_rank = lambda sp: {'debut': 0, 'fin': 2}.get(sp['pin'], 1)      # « en premier / en dernier de sa catégorie » passe avant le tri choisi
    if cfg['mode'] == 'prix':
        spots.sort(key=lambda s: (pin_rank(s), s['rank'], s['name']))
        return spots
    team_edge = -1 if cfg['team_spot'] == 'debut' else 1

    def key(sp):
        how = cfg['sort'].get(sp['tier'], 'prix')
        p = pin_rank(sp)
        if how == 'equipe':
            own = 0 if sp['kind'] == 'joueur' else team_edge        # le spot équipe ferme (ou ouvre) le bloc de son équipe
            return (p, sp['team'] or '\uffff', own, sp['rank'], sp['name'])
        if how == 'prix_desc':
            return (p, '', 0, -sp['rank'], sp['name'])
        if how == 'alpha':
            return (p, '', 0, 0, sp['name'])
        return (p, '', 0, sp['rank'], sp['name'])

    by_tier = {t: sorted((sp for sp in spots if sp['tier'] == t), key=key) for t in cfg['order']}
    out = []
    if cfg['mode'] == 'tiers':
        for t in cfg['order']:
            out += by_tier[t]
        return out
    # rythme: à chaque tour, `pace[t]` spots de chaque catégorie (dans l'ordre choisi), jusqu'à épuisement; pace 0 = en finale.
    # `start[t]`: la catégorie n'entre dans les tours qu'à partir de ce n° de spot (si plus rien d'autre ne reste, elle entre plus tôt).
    live = [t for t in cfg['order'] if cfg['pace'].get(t, 0) > 0]
    queues = {t: list(by_tier[t]) for t in cfg['order']}
    start = cfg.get('start') or {}
    while any(queues[t] for t in live):
        ready = [t for t in live if queues[t] and start.get(t, 0) <= len(out) + 1]
        if not ready:                                                   # tous les autres sont épuisés: la prochaine catégorie prévue entre tout de suite
            ready = [min((t for t in live if queues[t]), key=lambda t: start.get(t, 0))]
        for t in live:
            if t not in ready:
                continue
            for _ in range(cfg['pace'][t]):
                if queues[t]:
                    out.append(queues[t].pop(0))
    for t in cfg['order']:
        if t not in live:
            out += queues[t]
    return out


def tier_summary(view: dict, spots: list[dict]) -> list[dict]:
    """Catégories dans l'ordre choisi, avec leur nombre de spots (pour l'écran de réglage)."""
    cfg = view['export_sort']
    counts = {}
    for sp in spots:
        counts[sp['tier']] = counts.get(sp['tier'], 0) + 1
    return [{'id': t, 'label': TIER_LABELS[t], 'n': counts.get(t, 0), 'sort': cfg['sort'].get(t, 'prix'), 'pace': cfg['pace'].get(t, 0),
             'start': (cfg.get('start') or {}).get(t, 0)} for t in cfg['order']]


def check(view: dict, spots: list[dict]) -> list[dict]:
    """Problèmes à corriger (error) ou à connaître (warning) avant l'import dans Whatnot."""
    issues = []
    names = {}
    for s in spots:
        names.setdefault(s['name'], []).append(s)
        if s['missing_price']:
            issues.append({'level': 'error', 'code': 'prix_manquant', 'spot': s['name'], 'message': 'Prix fixe manquant'})
        if len(s['name']) > NAME_MAX:
            issues.append({'level': 'warning', 'code': 'nom_long', 'spot': s['name'], 'message': f'Nom de {len(s["name"])} caractères (max conseillé {NAME_MAX}), sera tronqué'})
        if len(s['description']) > DESC_MAX:
            issues.append({'level': 'warning', 'code': 'description_longue', 'spot': s['name'], 'message': f'Description de {len(s["description"])} caractères (max {DESC_MAX}), sera tronquée'})
    for n, lst in names.items():
        if len(lst) > 1:
            issues.append({'level': 'error', 'code': 'nom_double', 'spot': n, 'message': f'{len(lst)} spots portent le même nom'})
    if view['totals']['a_classer']:
        issues.append({'level': 'warning', 'code': 'a_classer', 'spot': '', 'message': f"{view['totals']['a_classer']} joueur(s) sans équipe non exportés (à classer)"})
    if not spots:
        issues.append({'level': 'error', 'code': 'vide', 'spot': '', 'message': 'Aucun spot à exporter'})
    return issues


def to_csv(view: dict, spots: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\r\n')
    w.writerow(['Spot Name', 'Price', 'Description'])
    for s in spots:
        price = s['price']
        price = int(price) if isinstance(price, (int, float)) and float(price).is_integer() else price
        w.writerow([s['name'][:NAME_MAX], price if price is not None else '', s['description'][:DESC_MAX]])
    return '\ufeff' + buf.getvalue()
