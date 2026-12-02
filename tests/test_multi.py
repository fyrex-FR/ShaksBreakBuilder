"""Breaks multi-sports: import à la demande d'une checklist CardVaults (réseau simulé), fusion des produits, prix modèle sans ventes."""
import importlib
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

CID = '2025-26-test-soccer-checklist'


def _card(player, team, set_, hit='none', cat='📄 Base/Autre', score=1.0):
    return {'Player': player, 'Team': team, 'Box Type': set_, 'Numbering': '', 'Hit Type': hit, 'Category': cat, 'Score': score, 'Year': '2025-26'}


CARDS = (
    [_card('Alice Star', 'Paris FC', 'Base Set')] * 2 + [_card('Alice Star', 'Paris FC', 'Autographs', 'auto', '✍️ Auto', 20.0)] * 2
    + [_card('Bob Mid', 'Lyon FC', 'Base Set'), _card('Bob Mid', 'Lyon FC', 'Rookie Base RC')]
    + [_card('Carl Low', 'Paris FC', 'Base Set'), _card('Dan Duo / Eli Duo', 'Lyon FC', 'Duals', 'auto', '✍️ Auto', 20.0)]
    + [_card('Paris FC', 'Paris FC', 'Team Cards'), _card('Fan Celebrity', '', 'Base Set')]
)


def fake_fetch(path, body=None, timeout=0):
    if path == '/sports':
        return [{'key': 'all', 'label': 'Tous'}, {'key': 'nba', 'label': 'NBA'}, {'key': 'soccer', 'label': 'Football (Soccer)'}]
    if path == '/sports/soccer/checklists':
        return {'master_key': 'parquet_master/soccer.parquet', 'checklists': [
            {'checklist_id': CID, 'year': '2025-26', 'rows': len(CARDS), 'display_name': '2025-26 Test Soccer Checklist'},
            {'checklist_id': 'autre-produit-soccer-checklist', 'year': '2024-25', 'rows': 3, 'display_name': '2024-25 Autre Produit'}]}
    if path == '/odds/soccer':
        return {'checklist_ids': [CID]}
    if path == f'/odds/soccer/{CID}':
        return {'set_summaries': {'Base Set': {'groups_present': ['hobby', 'value']}, 'Autographs': {'groups_present': ['hobby']},
                                  'Duals': {'groups_present': ['hobby']}, 'Rookie Base RC': {'groups_present': ['hobby', 'value']}}}
    if path == '/odds/mapping/detect':
        return {'checklists': [{'resolved': {'Base Set': 'Base Set', 'Autographs': 'Autographs', 'Duals': 'Duals', 'Rookie Base RC': 'Rookie Base RC'}}]}
    if path == '/analyze':
        assert body['sport_key'] == 'soccer' and body['checklist_ids'] == [CID]
        return {'cards': CARDS}
    if path.startswith('/rookies/'):
        raise urllib.error.HTTPError(path, 404, 'nf', None, None)
    raise AssertionError(path)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('BUILDER_DB', str(tmp_path / 't.db'))
    monkeypatch.delenv('BUILDER_PASSWORD', raising=False)
    import api.main as m
    importlib.reload(m)
    m.REGISTRY.fetch = fake_fetch
    c = TestClient(m.app)
    c.m = m
    return c


def test_sports_and_products_list(client):
    assert [s['key'] for s in client.get('/api/sports').json()] == ['nba', 'soccer']
    prods = client.get('/api/sports/soccer/products').json()
    assert [p['label'] for p in prods] == ['2025-26 Test Soccer', '2024-25 Autre Produit']      # « Checklist » retiré, plus récent d'abord
    assert prods[0]['has_odds'] and not prods[0]['imported'] and not prods[1]['has_odds']
    assert client.get('/api/sports/curling/products').status_code == 404


def test_import_and_build_empty_break(client):
    assert client.post('/api/products/import', json={'sport': 'soccer', 'checklist_id': 'inconnue-soccer-checklist'}).status_code == 404
    assert client.post('/api/products/import', json={'sport': 'soccer', 'checklist_id': '../../etc'}).status_code in (404, 422)
    r = client.post('/api/products/import', json={'sport': 'soccer', 'checklist_id': CID})
    assert r.status_code == 200 and r.json()['product'] == CID and [f['key'] for f in r.json()['formats']] == ['hobby', 'value']
    assert client.get('/api/sports/soccer/products').json()[0]['imported']
    cat = client.get('/api/catalog').json()
    assert CID in cat['products'] and 'update' in cat['products'] and any(s['product'] == CID and s['set'] == 'Autographs' for s in cat['sets'])
    pid = client.post('/api/projects', json={'name': 'Foot', 'template': 'vide'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    assert doc['lines'] == []
    v = client.get(f'/api/projects/{pid}/view').json()
    assert v['players'] == [] and v['totals']['spots'] == 0 and client.get(f'/api/projects/{pid}/export').json()['spots'] == []
    doc['lines'] = [{'product': CID, 'format': 'value', 'qty': 10, 'unit_price': 50}]
    assert client.put(f'/api/projects/{pid}', json=doc).status_code == 200
    v = client.get(f'/api/projects/{pid}/view').json()
    rows = {r['name']: r for r in v['players']}
    assert set(rows) == {'Alice Star', 'Bob Mid', 'Carl Low', 'Dan Duo', 'Eli Duo', 'Fan Celebrity'} and v['break_value'] == 500 and not v['has_sales']
    # format « value »: pas de cote pour Autographs/Duals -> les autos ne comptent pas dans cette box
    assert rows['Alice Star']['cartes'] == 2 and rows['Alice Star']['auto'] == 0 and rows['Dan Duo']['cartes'] == 0
    assert rows['Bob Mid']['rookie'] and not rows['Carl Low']['rookie']          # carte « RC » à un seul joueur
    assert all(r['fiabilite'] == 'modele' and not r['sales_ok'] and (r['indicatif'] or 0) >= 1 for r in v['players'])
    doc['lines'][0]['format'] = 'hobby'
    client.put(f'/api/projects/{pid}', json=doc)
    v = client.get(f'/api/projects/{pid}/view').json()
    rows = {r['name']: r for r in v['players']}
    assert rows['Alice Star']['auto'] == 2 and rows['Alice Star']['indicatif'] > rows['Carl Low']['indicatif']      # plus de cartes chasse = plus cher
    assert rows['Dan Duo']['auto'] == 1 and rows['Eli Duo']['auto'] == 1
    team = {t['team']: t for t in v['teams']}
    assert set(team) == {'Paris FC', 'Lyon FC', 'Sans équipe'} and team['Paris FC']['team_cards'] == 1
    assert rows['Fan Celebrity']['team'] == 'Sans équipe' and v['totals']['a_classer'] == 0       # sujet sans équipe: regroupé, pas laissé à classer
    sp = client.get(f'/api/projects/{pid}/export').json()['spots']
    assert sp and all(s['name'] for s in sp)
    assert client.get(f'/api/projects/{pid}/export.csv').status_code in (200, 422)


def test_unknown_product_or_format_rejected(client):
    pid = client.post('/api/projects', json={'name': 'x', 'template': 'vide'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    for line in ({'product': 'nope', 'format': 'hobby'}, {'product': 'update', 'format': 'box'}):
        assert client.put(f'/api/projects/{pid}', json=dict(doc, lines=[dict(line, qty=1, unit_price=10)])).status_code == 422


def test_nba_break_unchanged_by_registry(client):
    """Un break NBA 25-26 donne exactement la même vue qu'avant la généralisation (moteur de base vs moteur du projet)."""
    m = client.m
    doc = m.ENGINE.default_doc('x')
    assert m.REGISTRY.engine_for(doc).view(doc) == m.ENGINE.view(doc)
    sub = dict(doc, lines=[ln for ln in doc['lines'] if ln['product'] != 'underwraps'])     # comme « Gros break dimanche » (sans la ligne ballon)
    assert m.REGISTRY.engine_for(sub).view(sub) == m.ENGINE.view(sub) and len(m.ENGINE.view(sub)['players']) == 558


def test_mixed_sports_break_and_name_collisions(client):
    client.post('/api/products/import', json={'sport': 'soccer', 'checklist_id': CID})
    m = client.m
    doc = m.ENGINE.default_doc('mix')
    doc['lines'] += [{'product': CID, 'format': 'hobby', 'qty': 1, 'unit_price': 80}]
    v = m.REGISTRY.engine_for(doc).view(doc)
    by = {r['name']: r for r in v['players']}
    assert by['Cooper Flagg']['fiabilite'] == 'vendu' and by['Alice Star']['fiabilite'] == 'modele'     # les ventes NBA ne s'appliquent qu'au basket
    assert v['has_sales']


def test_product_list_sees_new_checklist_without_waiting_for_cache(client):
    """Une checklist ajoutée dans CardVaults après la 1re lecture doit apparaître (fresh=1) sans attendre l'expiration du cache."""
    assert len(client.get('/api/sports/soccer/products').json()) == 2
    base = fake_fetch

    def with_new(path, body=None, timeout=0):
        out = base(path, body, timeout)
        if path == '/sports/soccer/checklists':
            out = dict(out, checklists=out['checklists'] + [{'checklist_id': 'nouveau-produit-soccer-checklist', 'year': '2025-26', 'rows': 9, 'display_name': '2025-26 Nouveau Produit Checklist'}])
        return out
    client.m.REGISTRY.fetch = with_new
    assert len(client.get('/api/sports/soccer/products').json()) == 2                      # cache encore chaud
    fresh = client.get('/api/sports/soccer/products?fresh=1').json()
    assert len(fresh) == 3 and 'Nouveau Produit' in [p['label'] for p in fresh][0] + ''.join(p['label'] for p in fresh)
    assert len(client.get('/api/sports/soccer/products').json()) == 3                      # le cache est rafraîchi pour la suite
