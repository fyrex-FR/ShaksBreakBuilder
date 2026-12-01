# ShaksBreakBuilder

Outil d'aide à la construction d'un break PYP et export du fichier de spots pour Whatnot. Brief: `PRODUCT.md`.

## Lancer en local
```bash
# API (http://127.0.0.1:8020)
BUILDER_DB=/tmp/sbb.db uv run --with fastapi --with uvicorn python -m uvicorn api.main:app --port 8020
# Front (proxy /api -> 8020)
cd web && npm ci && npm run dev
# ou build servi par l'API: cd web && npm run build, puis http://127.0.0.1:8020
```
Sans `BUILDER_PASSWORD`, pas d'authentification (voir `.env.example`). La prod tourne sans mot de passe (choix de Xavier, 2026-11-30).

## Tests
```bash
uv run --with fastapi --with httpx --with pytest python -m pytest -q tests
cd web && npx tsc -b
```

## Structure
- `core/compute.py`: calcul de la vue d'un break (statut des sets selon les formats, compteurs de cartes, prix vendus ramenés à la valeur du break, prix indicatif, spots joueur/équipe). Fonctions pures.
- `core/export.py`: spots, contrôles (prix manquant, nom en double, noms trop longs) et CSV Whatnot.
- `api/`: FastAPI (projets en SQLite, auth par mot de passe partagé, sert `web/dist`).
- `web/`: React + TypeScript + Vite + Tailwind.
- `data/catalog.json` et `data/sales.json`: données figées, versionnées. `data/raw/` (instantanés CardVaults) est ignoré par Git.

## Données
```bash
python3 scripts/fetch_raw.py        # checklists, cotes et rapprochements CardVaults -> data/raw/ (lecture seule)
python3 scripts/build_catalog.py    # -> data/catalog.json
python3 scripts/build_sales.py      # data/sales-source/ -> data/sales.json
```
Corrections de type de set (Hoops Signs, Pristine Personal Endorsements…) et rapprochements de cotes manuels: en tête de `scripts/build_catalog.py`. Rien n'est écrit dans CardVaults.
Les ventes viennent de `data/sales-source/` (observations de PYP passés, sans acheteur); les remplacer demande de relire les bilans BreakRadar.

## Déployer (non fait)
Image unique (`Dockerfile`: build du front puis API qui le sert), port 8000, `/api/health`. Variables: `BUILDER_PASSWORD`, `BUILDER_SECRET`, volume persistant monté sur `/data` (base SQLite). Voir le skill `coolify-cloudflare-deploy`.

## Tous les sports, toutes les boxes
Un break démarre vide (« Nouveau break ») ou depuis le break NBA 2025-26. « Ajouter une box » liste les sports et les checklists de CardVaults; un produit inconnu est importé à la demande
(`core/importer.py`: `/analyze`, cotes, rapprochement des sets, rookies; lecture seule) et rangé dans `<dossier de la base>/bundles/<checklist>.json` (volume `/data` en prod).
`core/registry.py` fusionne les produits d'un break en catalogue et met le moteur en cache. Sans historique de ventes (autre sport que le basket), le prix indicatif vient d'un modèle sur les cartes
(`MODEL_*` dans `core/compute.py`, fiabilité « modele »); les 7 produits NBA 25-26 gardent leurs données précalculées et leurs ventes.
