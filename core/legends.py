"""Légendes pour l'ordre de passage de l'export: Hall of Fame (data/legends-source/HOF.json) + anciens joueurs retraités reconnus.

Le calcul de l'export accepte ensuite des corrections à la main joueur par joueur (sélecteur de catégorie dans l'onglet Export),
donc cette liste n'a pas besoin d'être parfaite: on y met les retraités dont on est sûr.
"""
# Retraités qui ne sont pas au Hall of Fame (à compléter; vérifié à la main sur les 559 joueurs du catalogue 2025-26)
LEGENDS_EXTRA = [
    'Joe Johnson', 'Kendrick Perkins', 'Antoine Walker', 'Glen Rice', 'Jalen Rose', 'JR Smith', 'Michael Finley', 'DeSagana Diop',
    'Nate Robinson', 'Rip Hamilton', 'Tayshaun Prince', 'Monta Ellis', 'Steve Francis', 'Trevor Ariza', 'Al Harrington',
    'Darius Miles', 'Elton Brand', 'Robert Horry', 'Jason Williams', 'Tony Allen', 'T.J. Ford', 'Courtney Lee', 'Eddy Curry',
    'John Starks', 'Anderson Varejao', 'Jameer Nelson', "Amar'e Stoudemire", 'Stephon Marbury', 'Mike Bibby', 'Spud Webb',
    'Peja Stojakovic', 'Zach Randolph', 'Metta World Peace', 'Udonis Haslem', 'Larry Johnson', 'Derek Fisher', 'Jerry Stackhouse',
    'Mark Jackson', 'Doc Rivers', 'Horace Grant', 'Steve Kerr', 'Ron Harper', 'Jason Terry', 'Rolando Blackman', 'Baron Davis',
    'Bobby Jackson', 'Ben Gordon', 'Brian Scalabrine', 'Caron Butler', 'Christian Laettner', 'Cuttino Mobley', 'Dale Ellis',
    'Muggsy Bogues', 'Rashard Lewis', 'Danny Green', 'Deron Williams', 'Eddie House', 'Jamal Crawford', 'Quentin Richardson',
    'Rudy Tomjanovich', 'Mark Price', 'Charles Oakley', 'Mike Miller', 'Shawn Kemp', 'Larry Hughes', 'Juwan Howard',
    'Nate McMillan', 'Richard Jefferson', 'Mo Williams', 'Ricky Davis', 'J.J. Barea', 'Ty Lawson', "Jermaine O'Neal", 'Norm Nixon',
    'Kenyon Martin Sr.', 'Evan Turner', 'Nene', 'Spencer Hawes', 'Doug Christie', 'Derrick Rose', 'Penny Hardaway',
    # retraités signataires de Hoops 2026-27 (autos sans carte de base), vus le 2026-12-10
    'Joakim Noah', 'Luol Deng', 'Bill Cartwright', 'David West', 'Jason Richardson', 'JJ Redick', 'Nick Van Exel', 'Rudy Gay',
    'Mario Chalmers', 'Jeremy Lin', 'Brent Barry', 'Channing Frye', 'Boris Diaw',
]


def legend_keys() -> set[str]:
    """Clés joueur (basket) des légendes: Hall of Fame + LEGENDS_EXTRA."""
    import json
    from pathlib import Path

    from .names import player_key
    try:
        hof = json.loads((Path(__file__).resolve().parent.parent / 'data' / 'legends-source' / 'HOF.json').read_text())
    except (OSError, ValueError):
        hof = []
    return {player_key(x['name']) for x in hof} | {player_key(n) for n in LEGENDS_EXTRA}
