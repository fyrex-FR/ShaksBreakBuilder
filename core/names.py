"""Normalisation des noms de joueurs (partagée par les scripts de données et le calcul)."""
import re
import unicodedata

# Variantes constatées dans les spots Whatnot -> orthographe des checklists CardVaults (clés repliées)
ALIASES = {
    'konknuppel': 'konknueppel',
    'yanickonanniederhause': 'yaniconanniederhauser',
    'yanickonanniederhauser': 'yaniconanniederhauser',
    # même joueur écrit autrement selon la checklist (ballon Under Wraps, ё cyrillique, suffixes Jr/Sr)
    'ronholland': 'ronhollandii',
    'ronaldhollandii': 'ronhollandii',
    'pennyhardaway': 'anferneehardaway',
    'bronnyjames': 'bronnyjamesjr',
    'egordmin': 'egordemin',
    'pjwashington': 'pjwashingtonjr',
    'xaviertillman': 'xaviertillmansr',
    # même joueur, prénom écrit en entier sur certaines checklists et abrégé sur d'autres (Topps imprime les deux selon le produit)
    'alexandresarr': 'alexsarr',
    'camjohnson': 'cameronjohnson',
    'cameronthomas': 'camthomas',
    'nicolasclaxton': 'nicclaxton',
    'vladgoldin': 'vladislavgoldin',
    'akeemolajuwon': 'hakeemolajuwon',   # ancienne graphie de Hakeem
}

# Lot de ballon Under Wraps écrit avec les seuls noms de famille (« Ewing/Billups/Divac/Nash/Howard »)
SURNAME_ONLY = {
    'ewing': 'Patrick Ewing',
    'billups': 'Chauncey Billups',
    'divac': 'Vlade Divac',
    'nash': 'Steve Nash',
    'howard': 'Dwight Howard',
}


def fold(s: str) -> str:
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)


def player_key(name: str) -> str:
    k = fold(name)
    return ALIASES.get(k, k)


def loose_key(key: str) -> str:
    """Clé sans suffixe Jr/Sr/II/III/IV (pour rapprocher « Walter Clayton » de « Walter Clayton Jr. »)."""
    return re.sub(r'(jr|sr|ii|iii|iv)$', '', key)


def clean_sale_name(name: str) -> str:
    """Retire le suffixe « new spot » des spots recréés."""
    return re.sub(r'\s+new\s*spot\s*$', '', name or '', flags=re.I).strip()


def split_players(raw: str) -> list[str]:
    return [x.strip() for x in re.split(r'\s*/\s*', raw or '') if x.strip()]


# Paires de noms proches mais bien distincts (vérifiées à la main): pas de typo
DISTINCT_OK = {
    frozenset({'jalenwilliams', 'jaylinwilliams'}), frozenset({'nikolajokic', 'nikolajovic'}), frozenset({'amariwilliams', 'markwilliams'}),
    frozenset({'garypayton', 'garypaytonii'}),
    frozenset({'larrynance', 'larrynancejr'}),   # père et fils
}


def audit_names(names, distinct_ok=DISTINCT_OK):
    """Repère les typos probables dans une liste de noms de joueurs (checklists CardVaults). Retourne une liste de (nom, raison).

    - majuscules en début de nom (« YJaylon »), minuscule dans le nom (« banchero »), caractères hors alphabet latin (ё cyrillique);
    - un même joueur écrit avec des majuscules différentes (« Lebron » / « LeBron »; les variantes d'accents seules sont ignorées);
    - deux noms presque identiques (une lettre d'écart) sans être une paire validée à la main (DISTINCT_OK).
    """
    import difflib
    out = []
    names = sorted(set(names))
    for n in names:
        if unicodedata.normalize('NFKD', n).isascii() is False:
            for ch in n:
                if ch.isalpha() and 'LATIN' not in unicodedata.name(ch, ''):
                    out.append((n, f'caractère non latin « {ch} »'))
                    break
        if re.match(r'^[A-Z]{2}[a-z]', n) and not re.match(r'^(Mc|Mac|De|Da|La|Le|Ja|Ty|Ke|Ka|Sh)', n):
            out.append((n, 'deux majuscules collées au début'))
        if any(w[:1].islower() for w in n.split() if w.lower() not in ('de', 'da', 'van', 'von', 'la', 'le', 'di', 'el')):
            out.append((n, 'mot en minuscule'))
    by_key = {}
    for n in names:
        by_key.setdefault(player_key(n), []).append(n)
    for v in by_key.values():
        by_fold = {}
        for x in v:
            by_fold.setdefault(x.casefold(), []).append(x)
        for variants in by_fold.values():
            if len(variants) > 1:
                out.append((' / '.join(sorted(variants)), 'même nom écrit avec des majuscules différentes'))
    keys = sorted(by_key)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if abs(len(a) - len(b)) <= 1 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.9 and frozenset({a, b}) not in distinct_ok \
                    and not (a.startswith(b) or b.startswith(a)):
                out.append((f'{by_key[a][0]} / {by_key[b][0]}', 'noms presque identiques'))
    # même nom de famille + prénom abrégé/en entier (« Alex » / « Alexandre »), ou même nom avec/sans suffixe (Jr/II/III)
    by_last = {}
    for k in keys:
        parts = _name_parts(by_key[k][0])
        if len(parts) >= 2:
            by_last.setdefault(parts[-1], []).append((k, parts))
    for group in by_last.values():
        for i, (a, pa) in enumerate(group):
            for b, pb in group[i + 1:]:
                if frozenset({a, b}) in distinct_ok:
                    continue
                fa, fb = pa[0], pb[0]
                if fa != fb and min(len(fa), len(fb)) >= 3 and (fa.startswith(fb) or fb.startswith(fa)):
                    out.append((f'{by_key[a][0]} / {by_key[b][0]}', 'même nom de famille, prénom abrégé ou en entier'))
                elif fa == fb and pa[1:-1] == pb[1:-1] and loose_key(a) == loose_key(b) and a != b:
                    out.append((f'{by_key[a][0]} / {by_key[b][0]}', 'même nom, avec et sans suffixe (Jr, II…)'))
    return sorted(set(out))


def _name_parts(name):
    """Mots repliés d'un nom, suffixe Jr/Sr/II/III/IV retiré: « Alex Sarr Jr. » -> ['alex', 'sarr']."""
    t = [x for x in re.split(r'\s+', (name or '').replace('.', '').replace("'", '')) if x]
    while len(t) > 1 and fold(t[-1]) in ('jr', 'sr', 'ii', 'iii', 'iv', 'v'):
        t = t[:-1]
    return [fold(x) for x in t if fold(x)]


# Typos connues dans le master CardVaults, pas encore corrigées (à retirer d'ici quand elles le sont).
KNOWN_OPEN = {
    # Net 2 Net NTN-29: le PDF Topps lui-même écrit « Jaylen Williams » pour un set de stars (Jalen Williams ?), à trancher
    'Jalen Williams / Jaylen Williams', 'Jaylen Williams / Jaylin Williams',
}
