# 1. Exporter toutes les pages d'un arbre Geneanet

`recuperer_pages.js` parcourt les pages **« Liste de toutes les personnes »** de l'arbre, une par une. Il enregistre sur votre ordinateur les lignes de chaque personne : nom, prénoms, années, parents, conjoints, année de mariage, numéro Sosa.

Le script tourne **dans votre navigateur, sur la page Geneanet déjà ouverte**. Il utilise donc votre propre connexion : il voit ce que vous voyez, et il passe la vérification anti-robots du site.

## Mode d'emploi

1. **Ouvrez la liste de l'arbre.** Sur l'arbre, cliquez sur la loupe (Rechercher), puis sur **Liste de toutes les personnes de l'arbre**.
   L'adresse ressemble à :
   ```
   https://gw.geneanet.org/PROPRIETAIRE?lang=fr&m=LIST_IND&pg=1&sz=500
   ```
   `sz=500` affiche 500 personnes par page : ajoutez-le à l'adresse s'il n'y est pas, il y aura moins de pages à charger.

2. **Ouvrez la console du navigateur.** Appuyez sur **F12** (ou Ctrl+Maj+J ; Cmd+Option+J sur Mac), puis allez dans l'onglet **Console**.
   La première fois, Chrome refuse le collage : tapez `allow pasting` (ou `autoriser le collage`), puis Entrée.

3. **Collez le script.** Copiez tout le contenu de [`recuperer_pages.js`](recuperer_pages.js), collez-le dans la console et appuyez sur **Entrée**.

4. **Laissez-le tourner.**
   - La console affiche `Page 12/147 : 500 personnes (total 6000)` ; le titre de l'onglet indique aussi l'avancement.
   - Il faut compter environ 8 minutes pour 150 pages, avec une pause de 1,5 à 3 s entre deux pages.
   - Un fichier est téléchargé toutes les 20 pages : `PROPRIETAIRE_liste_p001-020.html`, `…_p021-040.html`, etc. Si le navigateur le demande, **autorisez les téléchargements multiples**.
   - À la fin, la console affiche `Terminé : N personnes`.

5. **Rangez les fichiers.** Mettez tous les fichiers téléchargés dans un même dossier, par exemple `pages/`, puis passez à l'étape 2 : [mettre en base SQLite](../base/README.md).

## En cas d'arrêt
Si Geneanet ne répond plus (coupure réseau, vérification anti-robots), le script enregistre ce qu'il a déjà récupéré. La console affiche alors : `Arrêt à la page 57 … relancez avec DEBUT = 57`.
1. Rechargez la page Geneanet ; validez la vérification si elle s'affiche.
2. En haut du script, remplacez `const DEBUT = 1;` par `const DEBUT = 57;`.
3. Recollez le script dans la console.

Les réglages se trouvent en haut du script :

| Réglage | Défaut | Rôle |
|---|---|---|
| `DEBUT` | `1` | première page à récupérer |
| `PAR_FICHIER` | `20` | nombre de pages par fichier téléchargé |
| `PAUSE_MS` | `[1500, 3000]` | pause aléatoire entre deux pages, en millisecondes |

## Bon à savoir
- **Votre jeton de connexion n'est pas dans les fichiers** : le script ne garde que les lignes `<li>` des personnes. En revanche, une page enregistrée à la main avec Ctrl+S contient votre jeton : ne la partagez pas.
- **Personnes masquées :** si le propriétaire masque certaines personnes, souvent les vivants, elles ne sont pas dans la liste. Le total des pages peut donc être un peu inférieur au nombre annoncé par Geneanet.
- **Doublons :** le script s'arrête de lui-même quand une page est vide ou identique à la précédente.

## Aller plus loin : les fiches individuelles (facultatif)
La liste ne donne que les **années**. Les dates complètes, les lieux, les professions, les notes et les sources sont sur la fiche de chaque personne. Deux outils les récupèrent :

1. Créez d'abord la base ([étape 2](../base/README.md)), puis préparez la sélection de fiches :
   ```bash
   python export/preparer_fiches.py resultat/genealogie.db fiches_martin.js --nom MARTIN --sosa
   ```
   - `--nom` : les porteurs du nom, avec leurs conjoints et leurs parents (option répétable) ;
   - `--sosa` : les ancêtres directs ;
   - `--tout` : tout l'arbre, mais comptez environ 2,6 s par fiche, soit près de 50 h pour 70 000 personnes.
2. Sur n'importe quelle page de l'arbre, collez `fiches_martin.js` dans la console. Un fichier est téléchargé toutes les 200 fiches. En cas d'arrêt, mettez le numéro indiqué dans `DEBUT` et relancez.
3. Mettez ces fichiers dans un dossier `fiches/` et recréez la base : `python base/creer_base.py pages --fiches fiches --sortie resultat`.
