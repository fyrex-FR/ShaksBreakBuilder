"""Normalisation des noms de joueurs (partagée par les scripts de données et le calcul)."""
import re
import unicodedata

# Variantes constatées dans les spots Whatnot -> orthographe des checklists CardVaults (clés repliées)
ALIASES = {
    'konknuppel': 'konknueppel',
    'yanickonanniederhause': 'yaniconanniederhauser',
    'yanickonanniederhauser': 'yaniconanniederhauser',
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
