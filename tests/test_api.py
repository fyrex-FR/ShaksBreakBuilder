import importlib
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('BUILDER_DB', str(tmp_path / 't.db'))
    monkeypatch.delenv('BUILDER_PASSWORD', raising=False)
    import api.main as m
    importlib.reload(m)
    return TestClient(m.app)


def test_health_and_catalog(client):
    assert client.get('/api/health').json()['ok']
    c = client.get('/api/catalog').json()
    assert 'update' in c['products'] and len(c['default_break']) == 8


def test_project_lifecycle_and_export(client):
    pid = client.post('/api/projects', json={'name': 'Break test'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    v = client.get(f'/api/projects/{pid}/view').json()
    assert v['break_value'] == 5374 and v['totals']['spots'] == 96
    # mode fixe sans prix: export bloqué (422), forcé accepté
    doc['mode'] = 'fixe'
    assert client.put(f'/api/projects/{pid}', json=doc).status_code == 200
    assert client.get(f'/api/projects/{pid}/export.csv').status_code == 422
    assert client.post(f'/api/projects/{pid}/prefill', json={'coef': 0.9, 'step': 5}).status_code == 200
    r = client.get(f'/api/projects/{pid}/export.csv')
    assert r.status_code == 200 and r.content.startswith(b'\xef\xbb\xbfSpot Name,Price,Description')
    assert 'attachment' in r.headers['content-disposition']
    # copie et suppression
    cid = client.post('/api/projects', json={'name': 'Copie', 'from_id': pid}).json()['id']
    assert client.get(f'/api/projects/{cid}').json()['doc']['name'] == 'Copie'
    assert client.delete(f'/api/projects/{cid}').status_code == 200
    assert client.get(f'/api/projects/{cid}').status_code == 404


def test_validation(client):
    pid = client.post('/api/projects', json={'name': 'v'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    bad = dict(doc, lines=[{'product': 'update', 'format': 'inconnu', 'qty': 1, 'unit_price': 10}])
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    bad = dict(doc, players={'nobody': {'spot': 'joueur'}})
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    bad = dict(doc, players={'cooperflagg': {'spot': 'nimporte'}})
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    bad = dict(doc, mode='autre')
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422


def test_auth(tmp_path, monkeypatch):
    monkeypatch.setenv('BUILDER_DB', str(tmp_path / 'a.db'))
    monkeypatch.setenv('BUILDER_PASSWORD', 'secret-test')
    monkeypatch.setenv('BUILDER_COOKIE_SECURE', '0')
    import api.main as m
    importlib.reload(m)
    c = TestClient(m.app)
    assert c.get('/api/health').status_code == 200              # santé publique
    assert c.get('/api/projects').status_code == 401
    assert c.post('/api/login', json={'password': 'faux'}).status_code == 401
    assert c.post('/api/login', json={'password': 'secret-test'}).status_code == 200
    assert c.get('/api/projects').status_code == 200
    c.post('/api/logout')
    assert c.get('/api/session').json()['authenticated'] is False


def test_unknown_asset_is_404(client):
    r = client.get('/assets/index-xxxx.css')
    assert r.status_code == 404 and r.headers['cache-control'] == 'no-store'


def test_groups_validation(client):
    pid = client.post('/api/projects', json={'name': 'g'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    bad = dict(doc, players={'dylanharper': {'spot': 'groupe:g1'}})             # groupe absent
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    ok = dict(doc, groups={'g1': {'name': 'Mon groupe', 'price': 50}}, players={'dylanharper': {'spot': 'groupe:g1'}})
    assert client.put(f'/api/projects/{pid}', json=ok).status_code == 200
    v = client.get(f'/api/projects/{pid}/view').json()
    assert v['groups'][0]['n'] == 1 and v['totals']['spots_groupes'] == 1
    assert client.put(f'/api/projects/{pid}', json=dict(doc, groups={'X!': {'name': 'a'}})).status_code == 422


def test_name_format_api_and_csv(client):
    pid = client.post('/api/projects', json={'name': 'nf'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    assert doc['name_format']['rc'] is True
    assert client.put(f'/api/projects/{pid}', json=dict(doc, name_format=dict(doc['name_format'], team='abc'))).status_code == 422
    nf = dict(doc['name_format'], team='short', rc=False, insert=False)
    assert client.put(f'/api/projects/{pid}', json=dict(doc, name_format=nf)).status_code == 200
    lines = client.get(f'/api/projects/{pid}/export.csv').text.splitlines()
    flagg = next(l for l in lines if l.startswith('Cooper Flagg'))
    assert flagg.startswith('Cooper Flagg - Mavericks - ') and 'xInsert' not in flagg and ' RC' not in flagg


def test_prefill_scope_api(client):
    pid = client.post('/api/projects', json={'name': 'pf'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    assert client.put(f'/api/projects/{pid}', json=dict(doc, mode='fixe')).status_code == 200
    assert client.post(f'/api/projects/{pid}/prefill', json={'scope': 'equipes', 'step': 5}).status_code == 200
    d = client.get(f'/api/projects/{pid}').json()['doc']
    assert len(d['teams']) == 30 and not d['players']
    assert client.post(f'/api/projects/{pid}/prefill', json={'scope': 'nimporte'}).status_code == 422


def test_export_sort_api(client):
    pid = client.post('/api/projects', json={'name': 'tri'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    assert doc['export_sort']['order'][0] == 'petit'
    bad = dict(doc, export_sort=dict(doc['export_sort'], order=['star', 'star']))
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    bad = dict(doc, export_sort=dict(doc['export_sort'], overrides={'j:cooperflagg': 'dieu'}))
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    ok = dict(doc, export_sort=dict(doc['export_sort'], mode='tiers', order=['star', 'gros', 'rc', 'legende', 'groupe', 'petit'], overrides={'j:cooperflagg': 'petit'}))
    assert client.put(f'/api/projects/{pid}', json=ok).status_code == 200
    ex = client.get(f'/api/projects/{pid}/export').json()
    assert ex['tiers'][0]['id'] == 'star' and ex['spots'][0]['tier'] == 'star'
    flagg = next(s for s in ex['spots'] if s['key'] == 'cooperflagg')
    assert flagg['tier'] == 'petit' and flagg['tier_forced']
    bad = dict(ok, export_sort=dict(ok['export_sort'], pins={'j:cooperflagg': 'milieu'}))
    assert client.put(f'/api/projects/{pid}', json=bad).status_code == 422
    pinned = dict(ok, export_sort=dict(ok['export_sort'], pins={'j:cooperflagg': 'fin'}))
    assert client.put(f'/api/projects/{pid}', json=pinned).status_code == 200
    ex = client.get(f'/api/projects/{pid}/export').json()
    last_petit = [s for s in ex['spots'] if s['tier'] == 'petit'][-1]
    assert last_petit['key'] == 'cooperflagg' and last_petit['pin'] == 'fin'


def test_export_pace_api_validation(client):
    pid = client.post('/api/projects', json={'name': 'rythme'}).json()['id']
    doc = client.get(f'/api/projects/{pid}').json()['doc']
    assert doc['export_sort']['mode'] == 'rythme' and doc['export_sort']['pace']['petit'] == 6
    for bad in ({'petit': 99}, {'petit': -1}, {'dieu': 1}):
        assert client.put(f'/api/projects/{pid}', json=dict(doc, export_sort=dict(doc['export_sort'], pace=bad))).status_code == 422
    ok = dict(doc, export_sort=dict(doc['export_sort'], pace=dict(doc['export_sort']['pace'], petit=10, legende=1)))
    assert client.put(f'/api/projects/{pid}', json=ok).status_code == 200
    for bad in ({'gros': -1}, {'dieu': 10}, {'gros': 99999}):
        assert client.put(f'/api/projects/{pid}', json=dict(ok, export_sort=dict(ok['export_sort'], start=bad))).status_code == 422
    assert client.put(f'/api/projects/{pid}', json=dict(ok, export_sort=dict(ok['export_sort'], start={'gros': 40}))).status_code == 200
    ex = client.get(f'/api/projects/{pid}/export').json()
    assert next(t for t in ex['tiers'] if t['id'] == 'gros')['start'] == 40
    assert client.get(f'/api/projects/{pid}/export').json()['tiers'][0]['pace'] == 10
