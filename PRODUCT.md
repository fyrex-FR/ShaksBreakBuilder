# Shaks Break Builder — brief produit

**Qui**: Laurine (Shaks Collectibles), breakeuse Whatnot. Elle prépare des breaks « pick your player » (PYP) sur un mélange de boxes et doit décider quels joueurs ont leur propre spot, lesquels sont regroupés par équipe, et à quel prix chaque spot est mis en vente. Xavier fournit les données et maintient l'outil.

**Sur quoi**: ordinateur d'abord (travail sur tableau), utilisable sur téléphone.

**Action principale**: composer le break (boxes et prix), voir pour chaque joueur ce que le break peut contenir (cartes, autos, case hits, ballon) et à combien il est parti ailleurs, choisir les spots, fixer les prix, exporter le CSV collable dans Whatnot.

**Deux modes de prix**: départ à 1 € (enchère, prix indicatif = repère) ou prix fixe par spot (saisi à la main, pré-remplissage possible).

**Données**: checklists et cotes CardVaults (cartes par joueur, sets, formats), prix de spots réellement vendus (PYP passés, sans pseudo d'acheteur), repères de spots équipe de Shaks. Rien n'est inventé: un joueur jamais vendu seul est étiqueté « Estimé ».

**Ce que l'outil ne dit pas**: ni la valeur des cartes, ni ce qui sortira des boxes. Les compteurs sont des cartes qui existent dans les sets que les formats choisis peuvent contenir.

**Auth**: un mot de passe partagé. **Stockage**: un document JSON par break dans SQLite.

**Hors périmètre V1**: plusieurs utilisateurs, historique des versions, import du fichier de vente réel d'un break terminé, mise à jour automatique des prix vendus.
