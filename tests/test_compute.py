import copy
import json
from pathlib import Path

import pytest

from core.compute import Engine
from core.export import build_spots, check, to_csv

ROOT = Path(__file__).resolve().parent.parent
CAT = json.loads((ROOT / 'data' / 'catalog.json').read_text())
SALES = json.loads((ROOT / 'data' / 'sales.json').read_text())


@pytest.fixture(scope='module')
def eng():
    return Engine(CAT, SALES)


def row(view, name):
    return next(r for r in view['players'] if r['name'] == name)


def test_default_break_value(eng):
    assert eng.view(eng.default_doc())['break_value'] == 5374


def test_cooper_flagg_counts(eng):
    r = row(eng.view(eng.default_doc()), 'Cooper Flagg')
    assert (r['cartes'], r['auto'], r['auto_memo'], r['case_hit']) == (82, 23, 5, 14)
    assert r['ballon'] == 'nominatif'
    # 63 cartes hors Stadium + 19 cartes Stadium présentes dans la mega (cotes Topps)
    assert r['prix']['n'] >= 6 and 500 < r['indicatif'] < 800


def test_default_spots_match_workbook(eng):
    """Sans seuil (proportionnalité pure), on retrouve le classeur Excel de départ: 79 spots joueur."""
    d = eng.default_doc()
    d['no_mult_below'] = 0
    v = eng.view(d)
    assert v['totals']['spots_joueurs'] == 79 and v['totals']['spots_equipes'] == 30
    assert 1.3 < v['totals']['ratio_indicatif'] < 1.6


def test_no_multiplier_below_threshold(eng):
    from core.compute import scale_price
    # break plus grand que la source (×3,5): un spot parti à 1-3 € reste à 1-3 €, la part au-dessus est multipliée
    assert [scale_price(p, 3.5, 3) for p in (1, 2, 3)] == [1, 2, 3]
    assert scale_price(5, 3.5, 3) == 3 + 2 * 3.5
    assert scale_price(3.1, 3.5, 3) < 3.1 + 0.35            # pas de saut au seuil
    assert scale_price(5, 3.5, 0) == 17.5                    # 0 = proportionnel
    assert scale_price(1, 0.6, 3) == 1                       # Five Star (×0,6): jamais sous le prix de départ
    v = eng.view(eng.default_doc())
    assert v['no_mult_below'] == 3 and v['totals']['spots_joueurs'] == 66
    assert 1.15 < v['totals']['ratio_indicatif'] < 1.35
    assert abs(row(v, 'Cooper Flagg')['indicatif'] - 642) < 15   # les gros prix bougent à peine
    assert row(v, 'Stephon Castle')['indicatif'] > 80


def test_removing_underwraps_removes_ballon(eng):
    d = eng.default_doc()
    d['lines'] = [ln for ln in d['lines'] if ln['product'] != 'underwraps']
    r = row(eng.view(d), 'Cooper Flagg')
    assert r['ballon'] is None
    assert 'Ballon' not in r['spot_name']


def test_format_changes_cards(eng):
    d = eng.default_doc()
    base = row(eng.view(d), 'Cooper Flagg')['cartes']
    d['lines'] = [ln for ln in d['lines'] if not (ln['product'] == 'update' and ln['format'] == 'hobby')]
    assert row(eng.view(d), 'Cooper Flagg')['cartes'] < base        # sans l'Update hobby, moins de sets possibles


def test_prices_scale_with_break_value(eng):
    d = eng.default_doc()
    m1 = row(eng.view(d), 'Cooper Flagg')['prix']['median']
    d['lines'] = [dict(ln, unit_price=ln['unit_price'] * 2) for ln in d['lines']]
    m2 = row(eng.view(d), 'Cooper Flagg')['prix']['median']
    assert abs(m2 / m1 - 2) < 0.02


def test_source_toggle(eng):
    d = eng.default_doc()
    n_all = row(eng.view(d), 'Cooper Flagg')['prix']['n']
    d['sources_off'] = [x for x in eng.applicable_sources(d) if x not in ('Drew Hobby', 'Drew Value')]
    r = row(eng.view(d), 'Cooper Flagg')
    assert r['prix']['n'] == 2 and r['prix']['n_pyp'] == 2 and n_all > 2


def test_override_spot_and_threshold(eng):
    d = eng.default_doc()
    d['players']['anthonyedwards'] = {'spot': 'equipe'}
    assert row(eng.view(d), 'Anthony Edwards')['spot'] == 'equipe'
    d2 = eng.default_doc()
    d2['threshold'] = 100000
    v = eng.view(d2)
    assert v['totals']['spots_joueurs'] == 0 and v['totals']['spots_equipes'] >= 30


def test_set_type_override(eng):
    d = eng.default_doc()
    r0 = row(eng.view(d), 'Cooper Flagg')
    d['set_types']['hoops|Hoops Signs'] = 'insert'
    r1 = row(eng.view(d), 'Cooper Flagg')
    assert r1['auto'] <= r0['auto'] and r1['insert'] >= r0['insert']


def test_export_pdd_and_fixed(eng):
    d = eng.default_doc()
    v = eng.view(d)
    spots = build_spots(v)
    assert len(spots) == 96 and all(s['price'] == 1.0 for s in spots)
    assert not [i for i in check(v, spots) if i['level'] == 'error']
    # ordre: du moins au plus désirable
    assert spots[-1]['name'].startswith('Cooper Flagg')
    d['mode'] = 'fixe'
    v = eng.view(d)
    spots = build_spots(v)
    errs = [i for i in check(v, spots) if i['code'] == 'prix_manquant']
    assert len(errs) == 96


def test_prefill_then_export(eng):
    d = eng.default_doc()
    d['mode'] = 'fixe'
    d = eng.prefill(d, coef=0.8, step=5)
    v = eng.view(d)
    spots = build_spots(v)
    assert not [i for i in check(v, spots) if i['level'] == 'error']
    flagg = next(s for s in spots if s['name'].startswith('Cooper Flagg'))
    assert flagg['price'] % 5 == 0 and flagg['price'] > 400
    csv_text = to_csv(v, spots)
    assert csv_text.startswith('\ufeffSpot Name,Price,Description\r\n')
    assert v['totals']['sans_prix'] == 0 and v['totals']['fixed_total'] > 0


def test_prefill_keeps_manual_prices(eng):
    d = eng.default_doc()
    d['players']['cooperflagg'] = {'price': 777}
    d = eng.prefill(d, coef=1, step=1, only_missing=True)
    assert d['players']['cooperflagg']['price'] == 777


def test_team_spot_and_shaks_ref(eng):
    v = eng.view(eng.default_doc())
    t = next(t for t in v['teams'] if t['team'] == 'Boston Celtics')
    assert t['n_grouped'] > 0 and "reste de l'équipe" in t['spot_name']
    assert t['shaks_ref'] and abs(t['shaks_ref']['normalise'] - 89 * 5374 / 1530) < 0.2
    assert t['lots_ballon']


def test_player_detail(eng):
    d = eng.player_detail(eng.default_doc(), 'cooperflagg')
    assert d['cards'] and d['sales']
    assert all(c['status'] in ('oui', 'non', 'sans_cote', 'hors_break') for c in d['cards'])


def _all(eng, spot, doc=None):
    d = doc or eng.default_doc()
    for p in eng.view(d)['players']:
        if p['spot'] in ('joueur', 'equipe'):
            d['players'][p['key']] = {'spot': spot}
    return d


def test_pyt_whole_team_spots(eng):
    d = _all(eng, 'equipe')
    v = eng.view(d)
    assert v['totals']['spots_joueurs'] == 0 and v['totals']['spots_equipes'] == 30
    t = next(t for t in v['teams'] if t['team'] == 'Dallas Mavericks')
    assert t['whole'] and 'équipe entière' in t['spot_name']
    assert t['n_grouped'] == t['n_players'] - sum(1 for p in v['players'] if p['team'] == 'Dallas Mavericks' and p['spot'] == 'exclu')


def test_pyp_all_individual(eng):
    v = eng.view(_all(eng, 'joueur'))
    assert v['totals']['spots_equipes'] == 0 and v['totals']['spots_joueurs'] > 400


def test_mix_pyp_pyt(eng):
    """Équipe entière pour les Celtics, Flagg et Harper sortis en spots joueur, le reste par défaut."""
    d = eng.default_doc()
    for p in eng.view(d)['players']:
        if p['team'] == 'Boston Celtics':
            d['players'][p['key']] = {'spot': 'equipe'}
    d['players']['cooperflagg'] = {'spot': 'joueur'}
    v = eng.view(d)
    cel = next(t for t in v['teams'] if t['team'] == 'Boston Celtics')
    assert cel['whole'] and cel['n_individual'] == 0 and cel['shaks_ref']
    assert row(v, 'Cooper Flagg')['spot'] == 'joueur'
    mav = next(t for t in v['teams'] if t['team'] == 'Dallas Mavericks')
    assert not mav['whole'] and "reste de l'équipe" in mav['spot_name']


def test_custom_group_export_and_fixed(eng):
    d = eng.default_doc()
    d['groups'] = {'g1': {'name': 'Rookies Spurs', 'price': 120}}
    d['players']['dylanharper'] = {'spot': 'groupe:g1'}
    d['players']['stephoncastle'] = {'spot': 'groupe:g1'}
    v = eng.view(d)
    g = v['groups'][0]
    assert g['n'] == 2 and g['id'] == 'g1' and g['spot_name'].startswith('Rookies Spurs - ')
    assert row(v, 'Dylan Harper')['spot'] == 'groupe:g1'
    assert v['totals']['spots_groupes'] == 1 and v['totals']['spots'] == 95      # 64 joueurs + 30 équipes + 1 groupe
    spots = build_spots(v)
    assert any(s['kind'] == 'groupe' and s['name'].startswith('Rookies Spurs') for s in spots)
    d['mode'] = 'fixe'
    errs = [i for i in check(eng.view(d), build_spots(eng.view(d))) if i['code'] == 'prix_manquant']
    assert not any('Rookies Spurs' in e['spot'] for e in errs)     # le groupe a son prix


def test_deleted_group_falls_back(eng):
    d = eng.default_doc()
    d['players']['dylanharper'] = {'spot': 'groupe:g9'}             # groupe inexistant
    assert row(eng.view(d), 'Dylan Harper')['spot'] == 'joueur'


def test_no_orphan_players_and_ballon_names_merged(eng):
    """Régression: le lot de ballon « Ewing/Billups/Divac/Nash/Howard » ne doit pas créer de faux joueurs sans équipe."""
    players = CAT['players']
    assert [k for k, p in players.items() if not p['team']] == []
    for short in ('nash', 'ewing', 'billups', 'divac', 'howard', 'ronholland', 'pennyhardaway', 'bronnyjames'):
        assert short not in players
    v = eng.view(eng.default_doc())
    nash = row(v, 'Steve Nash')
    assert nash['team'] == 'Phoenix Suns' and nash['cartes'] > 0 and nash['ballon']


def test_stadium_odds_by_format(eng):
    """Cotes Topps (PDF): un set Stadium n'est compté que si la box choisie peut le contenir."""
    st = eng.set_status
    assert st('stadium', 'Stadium Squad', {'stadium': {'mega'}}) == 'oui'
    assert st('stadium', 'Rookie Shot', {'stadium': {'mega'}}) == 'non'               # Club Super Box seulement
    assert st('stadium', 'Rookie Shot', {'stadium': {'club_super'}}) == 'oui'
    assert st('stadium', 'Net Effect', {'stadium': {'hobby'}}) == 'non'               # Members Only seulement
    assert st('stadium', 'Net Effect', {'stadium': {'members_only'}}) == 'oui'
    assert st('stadium', 'Lets Go', {'stadium': {'members_only'}}) == 'oui'           # le seul set dans les deux familles
    assert st('stadium', 'Base', {'stadium': {'fat_pack'}}) == 'oui'
    assert not [s for s in CAT['sets'] if s['product'] == 'stadium' and s['groups'] is None]


def test_stadium_format_changes_counts(eng):
    d = eng.default_doc()
    mega = row(eng.view(d), 'Cooper Flagg')['cartes']
    for ln in d['lines']:
        if ln['product'] == 'stadium':
            ln['format'] = 'club_super'
    club = row(eng.view(d), 'Cooper Flagg')['cartes']
    assert mega == 82 and club != mega


def test_rookie_flag_comes_from_checklist_rookie_table():
    """RC = classe de draft 2025 de la table de l'app checklist. Castle (2024) n'est pas RC malgré son dual Hoops rookie/vétéran."""
    p = CAT['players']
    for k in ('cooperflagg', 'dylanharper', 'vjedgecombe', 'roccozikarsky'):
        assert p[k]['rookie'], k
    for k in ('stephoncastle', 'brandonmiller', 'dirknowitzki', 'rudygobert', 'gradeydick', 'jaylenwilliams'):
        assert not p[k]['rookie'], k
    # non drafté (donc absents de la table) mais cartes RC à un seul joueur: conservés par le repli
    assert p['ryannembhard']['rookie'] and p['caleblove']['rookie']
    # draft 2025 complété dans la table (picks 6 et 9 notamment)
    assert p['collinmurrayboyles']['rookie'] and p['trejohnsoniii']['rookie']


def test_name_format_default_is_historical_name(eng):
    v = eng.view(eng.default_doc())
    assert row(v, 'Cooper Flagg')['spot_name'] == 'Cooper Flagg RC - Dallas Mavericks - 23xAuto 5xAutoRelic 14xCaseHit 30xInsert Base Ballon'
    t = next(t for t in v['teams'] if t['team'] == 'Atlanta Hawks')
    assert t['spot_name'].startswith("Atlanta Hawks (reste de l'équipe) - ") and 'xInsert' not in t['spot_name'] and 'xCartes' not in t['spot_name']


def test_name_format_choices(eng):
    d = eng.default_doc()
    d['name_format'].update(team='short', rc=False, auto_memo=False, insert=False, base=False, ballon=False, cartes=True,
                            agg_label=False, agg_insert=True, agg_ballon=False)
    v = eng.view(d)
    assert row(v, 'Cooper Flagg')['spot_name'] == 'Cooper Flagg - Mavericks - 23xAuto 14xCaseHit 82xCartes'
    t = next(t for t in v['teams'] if t['team'] == 'Atlanta Hawks')
    assert t['spot_name'].startswith('Hawks - ') and 'xInsert' in t['spot_name'] and 'Ballon' not in t['spot_name']
    d['name_format'].update(team='none')
    assert row(eng.view(d), 'Cooper Flagg')['spot_name'] == 'Cooper Flagg - 23xAuto 14xCaseHit 82xCartes'


def test_short_team_names():
    from core.compute import short_team
    assert [short_team(t) for t in ('Dallas Mavericks', 'Portland Trail Blazers', 'Philadelphia 76ers', 'Los Angeles Lakers', 'Golden State Warriors', 'Oklahoma City Thunder')] == \
        ['Mavericks', 'Trail Blazers', '76ers', 'Lakers', 'Warriors', 'Thunder']
    assert all(short_team(t) != t for t in CAT['teams'])


def test_normalize_old_doc(eng):
    old = eng.default_doc()
    for k in ('groups', 'name_format'):
        old.pop(k)
    n = eng.normalize(old)
    assert n['groups'] == {} and n['name_format']['team'] == 'full'


def test_prefill_scopes_and_shaks_basis(eng):
    d = eng.default_doc()
    d['mode'] = 'fixe'
    only_t = eng.prefill(d, coef=1.0, step=5, scope='equipes')
    assert not only_t['players'] and len(only_t['teams']) == 30
    assert all(t['price'] % 5 == 0 and t['price'] >= 5 for t in only_t['teams'].values())
    only_p = eng.prefill(d, scope='joueurs')
    assert only_p['players'] and not only_p['teams']
    # équipe entière + repère Shaks: le prix part du repère ramené au break
    w = eng.default_doc()
    for p in eng.view(w)['players']:
        if p['team'] == 'Boston Celtics':
            w['players'][p['key']] = {'spot': 'equipe'}
    ref = next(t for t in eng.view(w)['teams'] if t['team'] == 'Boston Celtics')
    assert ref['whole'] and ref['shaks_ref']
    sh = eng.prefill(w, step=1, scope='equipes', basis='shaks')['teams']['Boston Celtics']['price']
    assert sh == max(1, round(ref['shaks_ref']['normalise']))
    # équipe pas entière: repli sur l'indicatif
    mix = eng.prefill(eng.default_doc(), step=1, scope='equipes', basis='shaks')['teams']['Dallas Mavericks']['price']
    t = next(t for t in eng.view(eng.default_doc())['teams'] if t['team'] == 'Dallas Mavericks')
    assert not t['whole'] and mix == max(1, round(t['indicatif']))
    # ne touche pas aux prix déjà saisis
    d['teams']['Boston Celtics'] = {'price': 123}
    assert eng.prefill(d, scope='equipes')['teams']['Boston Celtics']['price'] == 123
    assert eng.prefill(d, scope='equipes', only_missing=False)['teams']['Boston Celtics']['price'] != 123


def test_audit_names_catches_typos():
    from core.names import audit_names
    found = dict(audit_names(['Jaylon Tyson', 'YJaylon Tyson', 'Paolo Banchero', 'Paolo banchero', 'Egor Dëmin', 'Egor Dёmin',
                              'LeBron James', 'Lebron James', 'Steve Nash', 'Hugo Gonzalez', 'Hugo González']))
    assert 'Jaylon Tyson / YJaylon Tyson' in found and 'YJaylon Tyson' in found
    assert 'Paolo banchero' in found and 'LeBron James / Lebron James' in found and 'Egor Dёmin' in found
    assert not [n for n in found if 'Steve Nash' in n or 'Gonz' in n]        # accents seuls: pas une typo


def test_catalog_has_no_new_suspect_names():
    """Un nom suspect de plus dans les checklists (typo type « YJaylon ») fait échouer ce test: corriger la source ou l'alias."""
    assert CAT['name_warnings'] == []


def test_debut_only_flag(eng):
    """42 joueurs n'ont que la carte NBA Debut Patch (Chrome Update): signalés pour les laisser dans le spot équipe."""
    v = eng.view(eng.default_doc())
    only = {r['name'] for r in v['players'] if r['debut_only']}
    assert len(only) == 42 and {'Moussa Cisse', 'Mohamed Diawara', 'Hunter Sallis'} <= only
    assert not row(v, 'Cooper Flagg')['debut_only']
    assert all(r['debut'] == r['cartes'] > 0 for r in v['players'] if r['debut_only'])
    mixed = [r for r in v['players'] if r['debut'] and not r['debut_only']]
    assert mixed and all(r['cartes'] > r['debut'] or r['ballon'] for r in mixed)
    d = eng.default_doc()
    d['lines'] = [ln for ln in d['lines'] if ln['product'] != 'update']        # sans Update, plus de carte Debut
    assert not [r for r in eng.view(d)['players'] if r['debut_only']]


def _spots(eng, mut=None):
    d = eng.default_doc()
    for p in eng.view(d)['players']:                       # un break lisible: tous les joueurs actifs ont leur spot
        if p['spot'] in ('joueur', 'equipe') and p['indicatif'] >= 5:
            d['players'][p['key']] = {'spot': 'joueur'}
    d['export_sort']['mode'] = 'tiers'                  # les tests de blocs partent du mode « par blocs »; le rythme a ses propres tests
    if mut:
        mut(d['export_sort'])
    v = eng.view(d)
    return build_spots(v), v


def test_export_sort_default_tiers_in_order(eng):
    spots, v = _spots(eng)
    seq = [s['tier'] for i, s in enumerate(spots) if i == 0 or spots[i - 1]['tier'] != s['tier']]
    assert seq == ['petit', 'legende', 'rc', 'gros', 'star']            # un seul bloc par catégorie, dans l'ordre demandé
    tier = {s['name'].split(' - ')[0].replace(' RC', ''): s['tier'] for s in spots if s['kind'] == 'joueur'}
    assert tier['Cooper Flagg'] == 'star' and tier["Shaquille O'Neal"] == 'legende' and tier['Kon Knueppel'] == 'star'
    assert spots[-1]['name'].startswith('Cooper Flagg')                  # la plus grosse star ferme le break
    assert all(not s['tier_forced'] for s in spots)


def test_export_sort_petits_by_team_with_team_spot_last(eng):
    spots, _ = _spots(eng)
    petits = [s for s in spots if s['tier'] == 'petit']
    teams_seq = [s['team'] for i, s in enumerate(petits) if i == 0 or petits[i - 1]['team'] != s['team']]
    assert teams_seq == sorted(teams_seq) and len(teams_seq) == len(set(teams_seq))   # un bloc par équipe, A -> Z
    for t in set(teams_seq):
        blk = [s for s in petits if s['team'] == t]
        if any(s['kind'] == 'equipe' for s in blk):
            assert blk[-1]['kind'] == 'equipe'                           # le spot équipe ferme le bloc de son équipe
    spots_d, _ = _spots(eng, lambda c: c.update(team_spot='debut'))
    blk = [s for s in spots_d if s['tier'] == 'petit' and s['team'] == 'Boston Celtics']
    assert blk[0]['kind'] == 'equipe'


def test_export_sort_reorder_override_and_modes(eng):
    spots, _ = _spots(eng, lambda c: c.update(order=['star', 'gros', 'rc', 'legende', 'groupe', 'petit']))
    assert spots[0]['tier'] == 'star' and spots[-1]['tier'] == 'petit'
    ov = _spots(eng, lambda c: c['overrides'].update({'j:cooperflagg': 'petit'}))[0]
    flagg = next(s for s in ov if s['key'] == 'cooperflagg')
    assert flagg['tier'] == 'petit' and flagg['tier_forced'] and flagg['tier_auto'] == 'star'
    part = _spots(eng, lambda c: c.update(team_spot='part'))[0]
    assert [s['kind'] for s in part if s['tier'] == 'equipe'] and all(s['kind'] == 'equipe' for s in part if s['tier'] == 'equipe')
    prix = _spots(eng, lambda c: c.update(mode='prix'))[0]
    assert [s['rank'] for s in prix] == sorted(s['rank'] for s in prix)
    desc = _spots(eng, lambda c: c['sort'].update(gros='prix_desc'))[0]
    g = [s['rank'] for s in desc if s['tier'] == 'gros']
    assert g == sorted(g, reverse=True)
    # RC: petit RC vs gros RC selon le seuil
    low = _spots(eng, lambda c: c.update(big_min=1000, rc_min=1000, star_min=100000))[0]
    assert not [s for s in low if s['tier'] in ('gros', 'star')] and [s for s in low if s['tier'] == 'rc']
    tiers_rc = {s['name'].split(' - ')[0].replace(' RC', ''): s['tier'] for s in _spots(eng)[0] if ' RC - ' in s['name']}
    assert tiers_rc['Cooper Flagg'] == 'star' and tiers_rc['Kon Knueppel'] == 'star' and 'rc' in tiers_rc.values()


def test_export_pin_first_or_last_of_its_category(eng):
    """« Il passe dans les derniers de son groupe »: un spot placé en dernier sort de son rang dans le tri de sa catégorie, dans tous les modes."""
    base = _spots(eng)[0]
    petits = [s for s in base if s['tier'] == 'petit' and s['kind'] == 'joueur']
    first = petits[0]                                           # premier joueur du tri par équipe
    stars = [s for s in base if s['tier'] == 'star']
    spots = _spots(eng, lambda c: c.update(pins={first['ov_key']: 'fin', stars[-1]['ov_key']: 'debut'}))[0]
    p2 = [s for s in spots if s['tier'] == 'petit']
    assert p2[-1]['key'] == first['key'] and p2[-1]['pin'] == 'fin'                 # dernier de sa catégorie malgré son équipe
    base_p = [s['key'] for s in base if s['tier'] == 'petit' and s['key'] != first['key']]
    assert [s['key'] for s in p2[:-1]] == base_p                                     # les autres gardent leur ordre
    assert [s for s in spots if s['tier'] == 'star'][0]['key'] == stars[-1]['key']
    assert sorted(s['key'] for s in spots) == sorted(s['key'] for s in base)        # rien de perdu ni de doublé
    # plusieurs spots en dernier: entre eux, le tri de la catégorie (prix croissant)
    two = _spots(eng, lambda c: c.update(pins={stars[-1]['ov_key']: 'fin', stars[0]['ov_key']: 'fin'}))[0]
    assert [s['key'] for s in two if s['tier'] == 'star'][-2:] == [stars[0]['key'], stars[-1]['key']]
    # mode rythme: le spot épinglé en dernier part dans le dernier tour des petits
    ry = _spots(eng, lambda c: c.update(mode='rythme', pins={first['ov_key']: 'fin'}))[0]
    assert [s for s in ry if s['tier'] == 'petit'][-1]['key'] == first['key']
    # mode prix: en dernier de toute la liste
    pr = _spots(eng, lambda c: c.update(mode='prix', pins={first['ov_key']: 'fin'}))[0]
    assert pr[-1]['key'] == first['key']
    # une clé inconnue ou une valeur fantaisiste ne casse rien
    assert [s['key'] for s in _spots(eng, lambda c: c.update(pins={'j:personne': 'fin', first['ov_key']: 'nimporte'}))[0]] == [s['key'] for s in base]


def test_export_rythme_category_starts_later(eng):
    """« Faire partir les gros plus tard »: une catégorie n'entre dans les tours qu'à partir du spot choisi."""
    d = eng.default_doc()
    for p in eng.view(d)['players']:
        if p['spot'] in ('joueur', 'equipe') and p['indicatif'] >= 5:
            d['players'][p['key']] = {'spot': 'joueur'}
    base = build_spots(eng.view(d))
    first_gros = next(i for i, s in enumerate(base) if s['tier'] == 'gros')
    d['export_sort']['start'] = {'gros': 60}
    spots = build_spots(eng.view(d))
    seq = [s['tier'] for s in spots]
    assert first_gros < 59 and seq.index('gros') >= 59                       # aucun gros avant le spot 60
    assert sorted(s['key'] for s in spots) == sorted(s['key'] for s in base)  # rien de perdu ni de doublé
    assert spots[-1]['tier'] == 'star'                                        # la finale ne bouge pas
    # départ au-delà de la fin des autres catégories: la catégorie entre quand il ne reste qu'elle (pas de boucle infinie)
    d['export_sort']['start'] = {'gros': 100000}
    far = [s['tier'] for s in build_spots(eng.view(d))]
    body = far[:len(far) - far.count('star')]
    assert set(body[body.index('gros'):]) == {'gros'} and len(far) == len(seq)
    # départ 0/1 = comportement d'avant
    d['export_sort']['start'] = {'gros': 1}
    assert [s['key'] for s in build_spots(eng.view(d))] == [s['key'] for s in base]


def test_legends_use_exact_keys():
    p = CAT['players']
    assert p['garypayton']['legende'] and not p['garypaytonii']['legende']      # le fils n'est pas la légende
    assert p['michaeljordan']['legende'] and p['dwighthoward']['legende'] and p['jalenrose']['legende']
    assert not p['lebronjames']['legende'] and not p['cooperflagg']['legende']
    from core.legends import legend_keys
    lk = legend_keys()
    assert {'joakimnoah', 'jjredick', 'nickvanexel', 'jeremylin', 'borisdiaw', 'brentbarry'} <= lk       # retraités Hoops 26/27
    assert 'garypaytonii' not in lk and 'brentbarry' in lk and 'jalenwilliams' not in lk


def test_export_rythme_default_mixes_categories_and_ends_with_stars(eng):
    d = eng.default_doc()
    for p in eng.view(d)['players']:
        if p['spot'] in ('joueur', 'equipe') and p['indicatif'] >= 5:
            d['players'][p['key']] = {'spot': 'joueur'}
    assert d['export_sort']['mode'] == 'rythme'
    spots = build_spots(eng.view(d))
    seq = [s['tier'] for s in spots]
    assert seq[-1] == 'star' and spots[-1]['name'].startswith('Cooper Flagg')
    n_star = seq.count('star')
    assert set(seq[-n_star:]) == {'star'}                        # les stars forment la finale
    body = seq[:-n_star]
    assert body[:6] == ['petit'] * 6 and body[6:8] == ['legende'] * 2   # un tour: 6 petits, 2 légendes, 1 RC, 1 gros
    assert body[8] == 'rc' and body[9] == 'gros'
    half = body[:len(body) // 2]
    assert 'legende' in half and 'rc' in half and 'gros' in half  # les pics sont répartis, pas rejetés à la fin
    # dans chaque catégorie l'ordre interne est conservé (prix croissant pour les légendes)
    lg = [s['rank'] for s in spots if s['tier'] == 'legende']
    assert lg == sorted(lg)


def test_export_rythme_custom_pace_and_depletion(eng):
    d = eng.default_doc()
    for p in eng.view(d)['players']:
        if p['spot'] in ('joueur', 'equipe') and p['indicatif'] >= 5:
            d['players'][p['key']] = {'spot': 'joueur'}
    d['export_sort']['pace'].update(petit=10, legende=1, rc=0, gros=0)
    seq = [s['tier'] for s in build_spots(eng.view(d))]
    assert seq[:11] == ['petit'] * 10 + ['legende']
    assert seq.index('rc') > max(i for i, t in enumerate(seq) if t == 'legende')      # pace 0 = en finale, après les catégories du rythme
    d['export_sort']['pace'].update(petit=1, legende=1, rc=1, gros=1, star=1)
    seq2 = [s['tier'] for s in build_spots(eng.view(d))]
    assert sorted(seq) == sorted(seq2)                                  # le rythme ne perd ni ne duplique aucun spot


def test_audit_flags_first_name_variants_and_suffixes():
    from core.names import audit_names
    out = dict(audit_names(['Zed Quux', 'Zedrick Quux', 'Gary Payton', 'Gary Payton II', 'Wendell Carter', 'Wendell Carter Jr.', 'Jalen Williams', 'Jaylin Williams',
                            'Joe Johnson', 'Tre Johnson III', 'Mark Williams', 'Mo Williams']))
    assert 'Zed Quux / Zedrick Quux' in out and 'Wendell Carter / Wendell Carter Jr.' in out
    assert not any('Payton' in k or 'Johnson' in k for k in out)            # paires validées / prénoms sans rapport: pas de faux positif
    assert not any('Mark Williams' in k or 'Mo Williams' in k for k in out)


def test_name_variants_are_merged_and_old_projects_migrate(eng):
    from core.names import player_key
    assert player_key('Alexandre Sarr') == player_key('Alex Sarr') == 'alexsarr'
    assert 'alexandresarr' not in eng.cat['players'] and eng.cat['players']['alexsarr']['name'] == 'Alex Sarr'
    d = eng.default_doc()
    d['players'] = {'alexandresarr': {'spot': 'joueur', 'price': 12}, 'cooperflagg': {'spot': 'joueur'}}
    n = eng.normalize(d)
    assert n['players'] == {'alexsarr': {'spot': 'joueur', 'price': 12}, 'cooperflagg': {'spot': 'joueur'}}      # le choix suit le joueur fusionné
    d['players']['alexsarr'] = {'spot': 'equipe'}
    assert eng.normalize(d)['players']['alexsarr'] == {'spot': 'equipe'}                                         # un choix déjà fait sur la clé conservée gagne
    sarr = [r for r in eng.view(n)['players'] if r['key'] == 'alexsarr'][0]
    assert sarr['cartes'] >= 18


def test_sources_follow_season(eng):
    """Un break 2026-27 se price sur les PYP 2026-27 (Flagship), pas sur Stadium/Five Star 2025-26."""
    d = eng.default_doc()
    assert all(eng.sources[x]['season'] == '2025-26' for x in eng.applicable_sources(d))
    d['lines'] = [{'product': '2026-27-topps-nba-hoops-basketball-checklist', 'format': 'box', 'qty': 6, 'unit_price': 270.0}]
    app = eng.applicable_sources(d)
    assert app and all(eng.sources[x]['season'] == '2026-27' for x in app) and len(app) == 9
    d['sources_off'] = [app[0]]
    ids = [s['id'] for s in eng.view(d)['sources']]
    assert ids == app and [s['included'] for s in eng.view(d)['sources']].count(False) == 1


def test_old_doc_keeps_unchecked_sources(eng):
    d = {'name': 'x', 'lines': [], 'sources': ['Drew Hobby']}
    off = eng.normalize(d)['sources_off']
    assert 'Drew Value' in off and 'Drew Hobby' not in off and not any('Flagship' in x for x in off)
