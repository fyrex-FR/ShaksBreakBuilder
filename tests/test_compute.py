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
    assert (r['cartes'], r['auto'], r['auto_memo'], r['case_hit']) == (63, 17, 5, 12)
    assert r['ballon'] == 'nominatif'
    assert r['nc_total'] == 33            # Stadium mega: non coté, compté à part
    assert r['prix']['n'] >= 6 and 500 < r['indicatif'] < 800


def test_default_spots_match_workbook(eng):
    v = eng.view(eng.default_doc())
    assert v['totals']['spots_joueurs'] == 79 and v['totals']['spots_equipes'] == 30
    assert 1.3 < v['totals']['ratio_indicatif'] < 1.6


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
    d['sources'] = ['Drew Hobby', 'Drew Value']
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
    assert len(spots) == 109 and all(s['price'] == 1.0 for s in spots)
    assert not [i for i in check(v, spots) if i['level'] == 'error']
    # ordre: du moins au plus désirable
    assert spots[-1]['name'].startswith('Cooper Flagg')
    d['mode'] = 'fixe'
    v = eng.view(d)
    spots = build_spots(v)
    errs = [i for i in check(v, spots) if i['code'] == 'prix_manquant']
    assert len(errs) == 109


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
    assert all(c['status'] in ('oui', 'non', 'sans_cote', 'non_cote', 'hors_break') for c in d['cards'])
