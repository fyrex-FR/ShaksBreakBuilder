"""API ShaksBreakBuilder: catalogue (cartes/sets/ventes figés dans data/), projets de break, vue calculée, export Whatnot."""
import json
import os
import time
from typing import Literal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
import re

from pydantic import BaseModel, Field, field_validator, model_validator

from core.compute import EXPORT_SORT_DEFAULT, NAME_FORMAT_DEFAULT, PINS, SORT_CHOICES, SPOTS, TIERS, TYPES, Engine
from core.export import build_spots, check, tier_summary, to_csv
from core.registry import Registry

from . import auth
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title='ShaksBreakBuilder', docs_url=None, redoc_url=None, openapi_url=None)

CATALOG = json.loads((ROOT / 'data' / 'catalog.json').read_text())
SALES = json.loads((ROOT / 'data' / 'sales.json').read_text())
ENGINE = Engine(CATALOG, SALES)   # sert à normaliser les documents; chaque projet est calculé par le moteur de ses produits (REGISTRY.engine_for)
BUNDLES = Path(os.environ.get('BUILDER_BUNDLES') or Path(os.environ.get('BUILDER_DB') or ROOT / 'data' / 'builder.db').parent / 'bundles')
REGISTRY = Registry(CATALOG, SALES, BUNDLES)
SOURCE_IDS = {s['id'] for s in SALES['sources']}

_store: Store | None = None


def store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store


# ----------------------------------------------------------------------------- modèles
class Line(BaseModel):
    product: str
    format: str
    qty: int = Field(ge=0, le=500)
    unit_price: float = Field(ge=0, le=100000)

    @field_validator('format')
    @classmethod
    def _fmt(cls, v, info):
        p = info.data.get('product')
        prod = REGISTRY.products().get(p)
        if not prod or v not in {f['key'] for f in prod['formats']}:
            raise ValueError(f'format inconnu pour {p}: {v}')
        return v


class PlayerOv(BaseModel):
    spot: str | None = None
    price: float | None = Field(default=None, ge=0, le=100000)

    @field_validator('spot')
    @classmethod
    def _spot(cls, v):
        if v is not None and v not in SPOTS and not re.fullmatch(r'groupe:g[0-9a-z]{1,8}', v):
            raise ValueError('spot inconnu')
        return v


class TeamOv(BaseModel):
    price: float | None = Field(default=None, ge=0, le=100000)


class Group(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    price: float | None = Field(default=None, ge=0, le=100000)


class NameFormat(BaseModel):
    team: Literal['full', 'short', 'none'] = NAME_FORMAT_DEFAULT['team']
    rc: bool = NAME_FORMAT_DEFAULT['rc']
    auto: bool = NAME_FORMAT_DEFAULT['auto']
    auto_memo: bool = NAME_FORMAT_DEFAULT['auto_memo']
    memo: bool = NAME_FORMAT_DEFAULT['memo']
    case_hit: bool = NAME_FORMAT_DEFAULT['case_hit']
    insert: bool = NAME_FORMAT_DEFAULT['insert']
    base: bool = NAME_FORMAT_DEFAULT['base']
    ballon: bool = NAME_FORMAT_DEFAULT['ballon']
    cartes: bool = NAME_FORMAT_DEFAULT['cartes']
    agg_label: bool = NAME_FORMAT_DEFAULT['agg_label']
    agg_auto: bool = NAME_FORMAT_DEFAULT['agg_auto']
    agg_case_hit: bool = NAME_FORMAT_DEFAULT['agg_case_hit']
    agg_insert: bool = NAME_FORMAT_DEFAULT['agg_insert']
    agg_cartes: bool = NAME_FORMAT_DEFAULT['agg_cartes']
    agg_ballon: bool = NAME_FORMAT_DEFAULT['agg_ballon']


class ExportSort(BaseModel):
    mode: Literal['rythme', 'tiers', 'prix'] = EXPORT_SORT_DEFAULT['mode']
    pace: dict[str, int] = EXPORT_SORT_DEFAULT['pace']
    order: list[str] = Field(default=EXPORT_SORT_DEFAULT['order'], max_length=len(TIERS))
    sort: dict[str, str] = EXPORT_SORT_DEFAULT['sort']
    big_min: float = Field(default=EXPORT_SORT_DEFAULT['big_min'], ge=0, le=100000)
    star_min: float = Field(default=EXPORT_SORT_DEFAULT['star_min'], ge=0, le=100000)
    rc_min: float = Field(default=EXPORT_SORT_DEFAULT['rc_min'], ge=0, le=100000)
    team_spot: Literal['fin', 'debut', 'part'] = EXPORT_SORT_DEFAULT['team_spot']
    overrides: dict[str, str] = Field(default={}, max_length=700)
    pins: dict[str, str] = Field(default={}, max_length=700)
    start: dict[str, int] = {}

    @field_validator('start')
    @classmethod
    def _start(cls, v):
        if any(k not in TIERS or not 0 <= n <= 5000 for k, n in v.items()):
            raise ValueError('départ de catégorie invalide (n° de spot de 0 à 5000)')
        return v

    @field_validator('pins')
    @classmethod
    def _pins(cls, v):
        for k, p in v.items():
            if not re.fullmatch(r'[jeg]:.{1,80}', k) or p not in PINS:
                raise ValueError(f'place dans la catégorie invalide: {k}={p}')
        return v

    @field_validator('order')
    @classmethod
    def _order(cls, v):
        if len(set(v)) != len(v) or any(t not in TIERS for t in v):
            raise ValueError('ordre: catégories inconnues ou en double')
        return v

    @field_validator('sort')
    @classmethod
    def _sort(cls, v):
        if any(k not in TIERS or h not in SORT_CHOICES for k, h in v.items()):
            raise ValueError('tri invalide')
        return v

    @field_validator('pace')
    @classmethod
    def _pace(cls, v):
        if any(k not in TIERS or not 0 <= n <= 50 for k, n in v.items()):
            raise ValueError('rythme invalide (0 à 50 spots par tour)')
        return v

    @field_validator('overrides')
    @classmethod
    def _ov(cls, v):
        for k, t in v.items():
            if not re.fullmatch(r'[jeg]:.{1,80}', k) or t not in TIERS:
                raise ValueError(f'correction de catégorie invalide: {k}={t}')
        return v


class Doc(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    lines: list[Line] = Field(max_length=40)
    sources: list[str] = []
    sources_off: list[str] = []   # sources de ventes décochées (les autres de la saison du break comptent)
    mode: str = 'pdd'
    start_price: float = Field(default=1.0, gt=0, le=10000)
    threshold: float = Field(default=12.0, ge=0, le=100000)
    no_mult_below: float = Field(default=3.0, ge=0, le=100)
    set_types: dict[str, str] = {}
    players: dict[str, PlayerOv] = {}
    teams: dict[str, TeamOv] = {}
    groups: dict[str, Group] = Field(default={}, max_length=60)
    name_format: NameFormat = NameFormat()
    export_sort: ExportSort = ExportSort()

    @field_validator('groups')
    @classmethod
    def _groups(cls, v):
        bad = [k for k in v if not re.fullmatch(r'g[0-9a-z]{1,8}', k)]
        if bad:
            raise ValueError(f'identifiant de groupe invalide: {bad[:3]}')
        return v

    @model_validator(mode='after')
    def _spots_in_groups(self):
        for k, o in self.players.items():
            if o.spot and o.spot.startswith('groupe:') and o.spot[7:] not in self.groups:
                raise ValueError(f'{k}: groupe inexistant {o.spot}')
        return self

    @field_validator('mode')
    @classmethod
    def _mode(cls, v):
        if v not in ('pdd', 'fixe'):
            raise ValueError('mode: pdd ou fixe')
        return v

    @field_validator('sources', 'sources_off')
    @classmethod
    def _src(cls, v):
        bad = [s for s in v if s not in SOURCE_IDS]
        if bad:
            raise ValueError(f'sources inconnues: {bad}')
        return v

    @field_validator('set_types')
    @classmethod
    def _st(cls, v):
        set_keys = {f"{x['product']}|{x['set']}" for x in REGISTRY.sets()}
        for k, t in v.items():
            if k not in set_keys or t not in TYPES:
                raise ValueError(f'type de set invalide: {k}={t}')
        return v

    @field_validator('players')
    @classmethod
    def _pl(cls, v):
        known = REGISTRY.all_players()
        bad = [k for k in v if k not in known]
        if bad:
            raise ValueError(f'joueurs inconnus: {bad[:3]}')
        return v

    @field_validator('teams')
    @classmethod
    def _tm(cls, v):
        known = REGISTRY.all_teams()
        bad = [k for k in v if k not in known]
        if bad:
            raise ValueError(f'équipes inconnues: {bad[:3]}')
        return v


class NewProject(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    from_id: str | None = None
    template: Literal['nba', 'vide'] = 'nba'    # 'nba' = break de référence 2025-26 (5 374 €); 'vide' = aucune box, on choisit sport et produits


class ImportProduct(BaseModel):
    sport: str = Field(pattern=r'^[a-z0-9_]{2,20}$')
    checklist_id: str = Field(min_length=4, max_length=140)


class Prefill(BaseModel):
    coef: float = Field(default=1.0, gt=0, le=20)
    step: float = Field(default=1.0, gt=0, le=1000)
    only_missing: bool = True
    scope: Literal['tout', 'joueurs', 'equipes'] = 'tout'
    basis: Literal['indicatif', 'shaks'] = 'indicatif'


class Login(BaseModel):
    password: str


# ---------------------------------------------------------------------------- auth
def require_auth(request: Request):
    if auth.enabled() and not auth.valid_token(request.cookies.get(auth.COOKIE)):
        raise HTTPException(401, 'connexion requise')


@app.get('/api/health')
def health():
    return {'ok': True, 'players': len(CATALOG['players']), 'sales': len(SALES['sales'])}


@app.get('/api/session')
def session(request: Request):
    return {'auth_required': auth.enabled(), 'authenticated': (not auth.enabled()) or auth.valid_token(request.cookies.get(auth.COOKIE))}


@app.post('/api/login')
def login(body: Login, response: Response):
    if not auth.enabled():
        return {'ok': True}
    if not auth.check_password(body.password):
        time.sleep(0.6)
        raise HTTPException(401, 'mot de passe incorrect')
    response.set_cookie(auth.COOKIE, auth.make_token(), max_age=auth.MAX_AGE, httponly=True, samesite='lax',
                        secure=os.environ.get('BUILDER_COOKIE_SECURE', '1') == '1')
    return {'ok': True}


@app.post('/api/logout')
def logout(response: Response):
    response.delete_cookie(auth.COOKIE)
    return {'ok': True}


# ------------------------------------------------------------------------- catalogue
@app.get('/api/catalog', dependencies=[Depends(require_auth)])
def catalog():
    return {
        'season': CATALOG['season'],
        'products': REGISTRY.products(),
        'sets': [{k: s[k] for k in ('product', 'set', 'type', 'type_cardvaults', 'cards', 'groups', 'note')} for s in REGISTRY.sets()],
        'teams': sorted(REGISTRY.all_teams()),
        'default_break': CATALOG['default_break'],
        'types': TYPES,
    }


@app.get('/api/sports', dependencies=[Depends(require_auth)])
def sports():
    try:
        return REGISTRY.sports()
    except Exception as e:
        raise HTTPException(502, f'CardVaults indisponible: {e}')


@app.get('/api/sports/{sport}/products', dependencies=[Depends(require_auth)])
def sport_products(sport: str, fresh: int = 0):
    try:
        return REGISTRY.sport_products(sport, bool(fresh))
    except KeyError:
        raise HTTPException(404, 'sport inconnu')
    except Exception as e:
        raise HTTPException(502, f'CardVaults indisponible: {e}')


@app.post('/api/products/import', dependencies=[Depends(require_auth)])
def import_product(body: ImportProduct):
    """Importe une checklist CardVaults (lecture seule) pour pouvoir l'ajouter à un break."""
    try:
        pid = REGISTRY.import_product(body.sport, body.checklist_id)
    except KeyError:
        raise HTTPException(404, 'checklist inconnue pour ce sport')
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        raise HTTPException(502, f'Import impossible: {e}')
    return {'product': pid, **REGISTRY.products()[pid]}


# --------------------------------------------------------------------------- projets
def _project(pid: str):
    p = store().get(pid)
    if not p:
        raise HTTPException(404, 'projet introuvable')
    p['doc'] = ENGINE.normalize(p['doc'])   # projets créés avant l'ajout des groupes / du format de nom
    return p


@app.get('/api/projects', dependencies=[Depends(require_auth)])
def projects():
    return store().list()


@app.post('/api/projects', dependencies=[Depends(require_auth)])
def new_project(body: NewProject):
    if body.from_id:
        doc = _project(body.from_id)['doc']
        doc['name'] = body.name
    else:
        doc = ENGINE.default_doc(body.name, empty=body.template == 'vide')
    return {'id': store().create(body.name, doc)}


@app.get('/api/projects/{pid}', dependencies=[Depends(require_auth)])
def get_project(pid: str):
    return _project(pid)


@app.put('/api/projects/{pid}', dependencies=[Depends(require_auth)])
def put_project(pid: str, doc: Doc):
    _project(pid)
    d = doc.model_dump()
    # ne garder que les surcharges utiles (évite de grossir le document)
    d['players'] = {k: {kk: vv for kk, vv in v.items() if vv is not None} for k, v in d['players'].items()}
    d['players'] = {k: v for k, v in d['players'].items() if v}
    d['teams'] = {k: v for k, v in d['teams'].items() if v.get('price') is not None}
    d['groups'] = {k: {kk: vv for kk, vv in v.items() if vv is not None} for k, v in d['groups'].items()}
    store().save(pid, d)
    return {'ok': True}


@app.delete('/api/projects/{pid}', dependencies=[Depends(require_auth)])
def del_project(pid: str):
    if not store().delete(pid):
        raise HTTPException(404, 'projet introuvable')
    return {'ok': True}


@app.get('/api/projects/{pid}/view', dependencies=[Depends(require_auth)])
def project_view(pid: str):
    doc = _project(pid)['doc']
    return REGISTRY.engine_for(doc).view(doc)


@app.get('/api/projects/{pid}/players/{key}', dependencies=[Depends(require_auth)])
def player_detail(pid: str, key: str):
    doc = _project(pid)['doc']
    d = REGISTRY.engine_for(doc).player_detail(doc, key)
    if d is None:
        raise HTTPException(404, 'joueur inconnu')
    return d


@app.post('/api/projects/{pid}/prefill', dependencies=[Depends(require_auth)])
def prefill(pid: str, body: Prefill):
    p = _project(pid)
    new = REGISTRY.engine_for(p['doc']).prefill(p['doc'], coef=body.coef, step=body.step, only_missing=body.only_missing, scope=body.scope, basis=body.basis)
    store().save(pid, new)
    return {'ok': True}


@app.get('/api/projects/{pid}/export', dependencies=[Depends(require_auth)])
def export_json(pid: str):
    doc = _project(pid)['doc']
    view = REGISTRY.engine_for(doc).view(doc)
    spots = build_spots(view)
    return {'spots': spots, 'issues': check(view, spots), 'tiers': tier_summary(view, spots), 'config': view['export_sort']}


@app.get('/api/projects/{pid}/export.csv', dependencies=[Depends(require_auth)])
def export_csv(pid: str, force: int = 0):
    p = _project(pid)
    view = REGISTRY.engine_for(p['doc']).view(p['doc'])
    spots = build_spots(view)
    errors = [i for i in check(view, spots) if i['level'] == 'error']
    if errors and not force:
        raise HTTPException(422, {'errors': errors})
    fname = ''.join(c if c.isalnum() or c in '-_' else '-' for c in p['name']).strip('-') or 'break'
    return Response(to_csv(view, spots), media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="{fname}-whatnot.csv"'})


# ---------------------------------------------------------------------------- front
WEB = ROOT / 'web' / 'dist'


@app.get('/{path:path}', include_in_schema=False)
def spa(path: str):
    if path.startswith('api/'):
        raise HTTPException(404)
    f = (WEB / path).resolve()
    if path and f.is_file() and WEB in f.parents:
        cache = 'public, max-age=31536000, immutable' if path.startswith('assets/') else 'no-cache'
        return FileResponse(f, headers={'Cache-Control': cache})
    # un fichier statique absent (pendant un déploiement) doit être une vraie 404, pas index.html (cache Cloudflare)
    if path.startswith('assets/') or Path(path).suffix in ('.js', '.css', '.map', '.woff2'):
        raise HTTPException(404, headers={'Cache-Control': 'no-store'})
    index = WEB / 'index.html'
    if not index.exists():
        return PlainTextResponse('Front non construit (cd web && npm run build)', status_code=503)
    return FileResponse(index, headers={'Cache-Control': 'no-cache'})
