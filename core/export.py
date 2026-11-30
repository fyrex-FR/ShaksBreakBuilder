"""Export Whatnot: CSV « Spot Name, Price, Description » + contrôles avant import."""
import csv
import io

from .compute import DESC_MAX, NAME_MAX


def build_spots(view: dict) -> list[dict]:
    """Spots à exporter, du moins au plus désirable (prix indicatif croissant)."""
    mode = view['mode']
    spots = []
    for r in view['players']:
        if r['spot'] == 'joueur':
            spots.append({'kind': 'joueur', 'key': r['key'], 'name': r['spot_name'], 'description': '',
                          'price': r['price'] if mode == 'fixe' else view['start_price'],
                          'rank': r['indicatif'] or 0, 'missing_price': mode == 'fixe' and not r['price']})
    for t in view['teams']:
        if t['n_grouped'] > 0:
            spots.append({'kind': 'equipe', 'key': t['team'], 'name': t['spot_name'], 'description': t['description'],
                          'price': t['price'] if mode == 'fixe' else view['start_price'],
                          'rank': t['indicatif'], 'missing_price': mode == 'fixe' and not t['price']})
    for g in view['groups']:
        if g['n'] > 0:
            spots.append({'kind': 'groupe', 'key': g['id'], 'name': g['spot_name'], 'description': g['description'],
                          'price': g['price'] if mode == 'fixe' else view['start_price'],
                          'rank': g['indicatif'], 'missing_price': mode == 'fixe' and not g['price']})
    spots.sort(key=lambda s: (s['rank'], s['name']))
    return spots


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
