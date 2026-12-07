# 1. Exporter un arbre Geneanet

Ces scripts fonctionnent pour **n'importe quel arbre Geneanet que vous pouvez consulter** : le vôtre, celui d'un cousin, un arbre partagé avec vous, ou un arbre public. Ils tournent **dans votre navigateur, sur une page Geneanet déjà ouverte** : ils utilisent votre propre connexion, voient ce que vous voyez et passent la vérification anti-robots du site.

| Script | Ce qu'il récupère | Durée indicative |
|---|---|---|
| [`recuperer_pages.js`](recuperer_pages.js) | **toutes les personnes** : nom, prénoms, années, parents, conjoints, année de mariage, Sosa | ~8 min pour 70 000 personnes |
| [`recuperer_toutes_fiches.js`](recuperer_toutes_fiches.js) | **la fiche de chaque personne** : dates complètes, lieux, professions, liens exacts, notes, sources | ~2,5 s par fiche : 1 000 ≈ 45 min, 70 000 ≈ 2 jours |
| [`recuperer_fiches.js`](recuperer_fiches.js) + [`preparer_fiches.py`](preparer_fiches.py) | les fiches d'une **sélection** : un nom de famille, vos ancêtres | selon la sélection |

Commencez toujours par `recuperer_pages.js` : c'est rapide, et c'est la base de tout le reste.

## Coller un script dans la console
1. Ouvrez **n'importe quelle page de l'arbre** sur Geneanet : sa page d'accueil, une fiche… L'adresse ressemble à `https://gw.geneanet.org/NOM_DE_L_ARBRE?lang=fr&…`. Si l'arbre n'est visible qu'une fois connecté, connectez-vous d'abord.
2. Ouvrez la console du navigateur : **F12** (ou Ctrl+Maj+J ; Cmd+Option+J sur Mac), onglet **Console**.
   La première fois, Chrome refuse le collage : tapez `allow pasting` (ou `autoriser le collage`), puis Entrée.
3. Copiez **tout** le contenu du script, collez-le dans la console, puis appuyez sur **Entrée**.
4. Si le navigateur le demande, **autorisez les téléchargements multiples** pour gw.geneanet.org.

Les scripts lisent toujours les pages **en français**, quelle que soit la langue de votre navigateur : les scripts Python lisent des mots comme « fils de » ou « marié ».

## a. Toutes les personnes : `recuperer_pages.js`
Le script parcourt les pages **Liste de toutes les personnes** de l'arbre, à raison de 500 personnes par page.
- La console affiche `Page 12/147 : 500 personnes (total 6000)` ; le titre de l'onglet indique aussi l'avancement.
- Un fichier est téléchargé toutes les 20 pages : `NOM_DE_L_ARBRE_liste_p001-020.html`, puis `…_p021-040.html`, etc.
- À la fin, la console affiche `Terminé : N personnes`.

Mettez tous ces fichiers dans un dossier `pages/`, puis passez à [l'étape 2](../base/README.md).

**En cas d'arrêt** (coupure réseau, vérification anti-robots), le script télécharge ce qu'il a déjà récupéré et affiche `Arrêt à la page 57 … relancez avec DEBUT = 57`. Rechargez la page, mettez `const DEBUT = 57;` en haut du script, puis recollez-le.

| Réglage en haut du script | Défaut | Rôle |
|---|---|---|
| `DEBUT` | `1` | première page à récupérer |
| `PAR_FICHIER` | `20` | pages par fichier téléchargé |
| `PAUSE_MS` | `[1500, 3000]` | pause aléatoire entre deux pages, en millisecondes |

## b. La fiche de chaque personne : `recuperer_toutes_fiches.js`
La liste ne donne que les années. Les **fiches** donnent tout le reste : dates complètes, lieux, professions, titres, notes, sources, et les liens exacts avec les parents, les conjoints et les enfants.

1. Ouvrez une page de l'arbre et collez `recuperer_toutes_fiches.js` dans la console.
2. Le script lit d'abord la liste de toutes les personnes (quelques minutes), puis charge les fiches une à une, avec une pause de 1,5 à 3 s entre deux.
3. Il télécharge un fichier toutes les 500 fiches : `NOM_DE_L_ARBRE_fiches_00001-00500.html`… La console affiche le pourcentage fait et le temps restant.
4. À la fin, mettez ces fichiers dans un dossier `fiches/`, puis créez la base :
   ```bash
   python base/creer_base.py pages --fiches fiches --sortie resultat
   ```

**Reprise automatique** : la progression est enregistrée dans le navigateur à chaque fichier téléchargé. Si l'onglet se ferme, si l'ordinateur se met en veille ou si Geneanet bloque :
- rouvrez une page de l'arbre, dans le même navigateur ;
- recollez le script : il affiche `Reprise : 3500/70000 fiches déjà récupérées` et continue.

Le lot en cours, 500 fiches au plus, est rechargé.

| Pour… | Faire |
|---|---|
| arrêter proprement | taper `geneanetStop = true` dans la console : le lot en cours est téléchargé, puis le script s'arrête |
| reprendre | recoller le script |
| tout recommencer | mettre `const RECOMMENCER = true;` en haut du script, puis le coller |
| changer la taille des fichiers | `PAR_FICHIER` (500 par défaut) |

Conseils pour un grand arbre (plusieurs dizaines de milliers de fiches) :
- **empêchez la mise en veille** de l'ordinateur ;
- laissez l'onglet ouvert, même en arrière-plan ;
- ne baissez pas la pause : des requêtes trop rapprochées peuvent vous faire bloquer par Geneanet. Le script attend lui-même de plus en plus longtemps quand le site ne répond plus, jusqu'à près de 3 min.

**Les fiches masquées** : la fiche d'une personne que le propriétaire a cachée, souvent un vivant, est enregistrée vide et comptée à part dans la console.

## c. Les fiches d'une sélection : `preparer_fiches.py` + `recuperer_fiches.js`
Pour ne récupérer que les fiches d'une famille ou de vos ancêtres, bien plus vite :
1. Créez d'abord la base ([étape 2](../base/README.md)) avec les pages de la liste.
2. Préparez un script contenant la sélection :
   ```bash
   python export/preparer_fiches.py resultat/genealogie.db fiches_martin.js --nom MARTIN --sosa
   ```
   - `--nom NOM` : les porteurs du nom, leurs conjoints et leurs parents (option répétable) ;
   - `--sosa` : les ancêtres directs (numéros Sosa, voir `base/sosa.py`).
3. Collez `fiches_martin.js` dans la console, sur une page de l'arbre. En cas d'arrêt, mettez dans `DEBUT` le numéro indiqué, puis recollez-le.
4. Recréez la base avec `--fiches fiches`, comme au point b.

## Confidentialité et bon usage
- **Votre jeton de connexion n'est jamais dans les fichiers** : les scripts ne gardent que les lignes des personnes ou le contenu des fiches. En revanche, une page enregistrée à la main avec Ctrl+S contient ce jeton : ne la partagez pas.
- Les scripts ne voient que **ce que votre compte voit déjà** : les personnes masquées restent absentes.
- Gardez un usage personnel et raisonnable : une seule requête à la fois, avec une pause entre deux. Ne lancez pas plusieurs scripts en même temps.
- L'arbre appartient à son auteur : demandez-lui son accord avant de diffuser les données.
