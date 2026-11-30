#!/usr/bin/env python3
"""Lit le PDF de cotes Topps de Stadium Club (data/odds-source/) et écrit data/odds-source/stadium_odds.json:
pour chaque set de la checklist CardVaults, les formats de box où il peut sortir (au moins un parallèle coté).

Pas de dépendance dans le dépôt: uv run --with pypdf python scripts/build_stadium_odds.py
Le script échoue si une ligne du PDF n'est rattachée à aucun set (hors IGNORED) ou si un set de la checklist n'a aucune cote.
"""
import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'data' / 'odds-source'
PDF = SRC / 'stadium-club-2025-26-odds.pdf'

# colonnes du PDF, dans l'ordre
COLUMNS = ['hobby', 'value', 'mega', 'club_super', 'fat_pack', 'members_only', 'members_club_super']

# set de la checklist CardVaults -> nom de la ligne « sans parallèle » du PDF
FAMILY = {
    'Abstract Autographs': 'ABSTRACT AUTOGRAPHS',
    'Base': 'BASE',
    'Base Cards Design Variation': 'DESIGN VARIATION',
    'Base Cards I Autograph Variation': 'BASE CARD AUTOGRAPHS',    # le PDF ne distingue pas I et II
    'Base Cards II Autograph Variation': 'BASE CARD AUTOGRAPHS',
    'Base Cards Image Variation': 'BASE IMAGE VARIATION',
    'Base Members Only': 'BASE MEMBERS ONLY',
    'Base Members Only II': 'BASE MEMBERS ONLY',                    # idem
    'Base Members Only Photo Variation Autographs': 'BASE MEMBERS ONLY PHOTO VARIATION AUTO',
    'Base Members Only Rookie Photo Variation': 'BASE MEMBERS ONLY ROOKIE PHOTO VARIATION',
    'Beam Team': 'BEAM TEAM',
    'Coming Into Focus': 'COMING INTO FOCUS',
    'Concentration': 'CONCENTRATION',
    'Cosigners': 'CO-SIGNERS',
    'Framed Greatness': 'FRAMED GREATNESS',
    'Fresh Frames Autographs': 'FRESH FRAMES AUTOGRAPHS',
    'In Case Of Emergency': 'IN CASE OF EMERGENCY',
    'Ink Exposure': 'INK EXPOSURE',
    'Legends Of The Lens Autographs': 'LEGENDS OF THE LENS AUTOGRAPHS',
    'Lets Go': "LET'S GO",
    'Lonestar Autographs': 'LONESTAR AUTOGRAPHS',
    'Members Only Cuts': 'MEMBERS ONLY CUTS',
    'Members Only Marks': 'MEMBERS ONLY MARKS',
    'Net Effect': 'NET EFFECT',
    'Oversized Stadium Club Basketball Card': 'OVERSIZED STADIUM CLUB BASKETBALL CARD',
    'Pure Focus': 'PURE FOCUS',
    'Rookie Photoshoot Polaroid Signatures': 'ROOKIE PHOTOSHOOT POLAROID SIGNATURES',
    'Rookie Shot': 'ROOKIE SHOT',
    'Rookie Takeover': 'ROOKIE TAKEOVER',
    'Rookie Takeover Autograph Parallel': 'ROOKIE TAKEOVER AUTOGRAPH REFRACTOR',
    'Stadium Club Collection Base Card': 'THE STADIUM CLUB COLLECTION BASE CARD',
    'Stadium Club Collection Chrome Base Card': 'THE STADIUM CLUB COLLECTION CHROME BASE CARD',
    'Stadium Club Collection Chrome Base Card Autographs': 'THE STADIUM CLUB COLLECTION CHROME BASE CARD AUTOGRAPH REFRACTOR',
    'Stadium Squad': 'STADIUM SQUAD',
    'The Follow Through': 'THE FOLLOW THROUGH',
    'The Main Stage': 'THE MAIN STAGE',
    'Triumvirates': 'TRIUMVIRATES',
    'Triumvirates Nickname': 'TRIUMVIRATES NICKNAME',
}
# lignes du PDF sans set équivalent dans la checklist (à relire si Topps en ajoute)
IGNORED = {'GOLD METAL FRAME'}

COLORS = ['GREEN', 'TURQUOISE', 'GOLD', 'ORANGE', 'BLACK', 'BLUE', 'LIGHT BLUE', 'LIME GREEN', 'PINK', 'PURPLE', 'YELLOW', 'GRAY',
          'RED', 'PLATINUM', 'PLATINUM BLUE', 'PULSAR', 'LAVENDER', 'INDIGO', 'DONUTS', 'BRONZE', 'NIGHT VISION', 'CLUB RESERVE',
          'GOLD RAINBOW FOILBOARD', 'SUPERFRACTOR']
PARALLELS = set(COLORS) | {f'{c} REFRACTOR' for c in COLORS}
VALUE = re.compile(r'^(-|\d+:[\d,]+)$')


def read_rows():
    text = '\n'.join(p.extract_text() for p in PdfReader(PDF).pages)
    rows, pending = [], ''
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(('2025-26 Topps', 'production,', 'Card HOBBY', '**Checklists')):
            continue
        cand = (pending + ' ' + line).strip()
        toks = cand.split()
        vals = []
        while toks and VALUE.match(toks[-1]) and len(vals) < len(COLUMNS):
            vals.insert(0, toks.pop())
        if len(vals) == len(COLUMNS) and toks:
            rows.append((' '.join(toks), vals))
            pending = ''
        else:
            pending = cand   # nom coupé sur deux lignes: on recolle avec la suivante
    if pending:
        raise SystemExit(f'ligne incomplète en fin de PDF: {pending!r}')
    return rows


def family_of(name):
    """Ligne du PDF -> nom de la famille (ligne sans parallèle): le plus long préfixe de FAMILY suivi d'un parallèle connu."""
    best = None
    for fam in set(FAMILY.values()):
        if name == fam or (name.startswith(fam + ' ') and name[len(fam) + 1:] in PARALLELS):
            if best is None or len(fam) > len(best):
                best = fam
    return best


def main():
    rows = read_rows()
    fam_formats = {}
    unassigned = []
    for name, vals in rows:
        fam = family_of(name)
        if fam is None:
            if name not in IGNORED and not any(name.startswith(i + ' ') for i in IGNORED):
                unassigned.append(name)
            continue
        present = fam_formats.setdefault(fam, {'formats': set(), 'rows': 0})
        present['rows'] += 1
        present['formats'] |= {c for c, v in zip(COLUMNS, vals) if v != '-'}
    if unassigned:
        sys.exit(f'{len(unassigned)} lignes du PDF sans set rattaché: {unassigned}')
    missing = [s for s, f in FAMILY.items() if f not in fam_formats]
    if missing:
        sys.exit(f'sets de la checklist sans cote dans le PDF: {missing}')
    out = {
        'source': 'Topps, 2025-26 Stadium Club Basketball Odds (PDF du 2026-09-30, data/odds-source/)',
        'columns': COLUMNS,
        'set_summaries': {s: {'groups_present': [c for c in COLUMNS if c in fam_formats[f]['formats']], 'rows': fam_formats[f]['rows'], 'odds_family': f}
                          for s, f in FAMILY.items()},
    }
    (SRC / 'stadium_odds.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(rows)} lignes lues, {len(fam_formats)} familles, {len(FAMILY)} sets de la checklist rattachés')


if __name__ == '__main__':
    main()
