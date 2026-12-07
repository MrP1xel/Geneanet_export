/* Récupère toutes les pages « Liste de toutes les personnes » d'un arbre Geneanet.

   Mode d'emploi :
   1. Ouvrez la page 1 de la liste, par exemple
      https://gw.geneanet.org/PROPRIETAIRE?lang=fr&m=LIST_IND&pg=1&sz=500
   2. Ouvrez la console : F12 (ou Ctrl+Maj+J), onglet « Console ».
      Chrome peut demander de taper « allow pasting » avant de coller.
   3. Collez tout ce fichier et appuyez sur Entrée.
   4. Le navigateur télécharge un fichier toutes les 20 pages
      (« PROPRIETAIRE_liste_p001-020.html »…). Acceptez les téléchargements multiples s'il le demande.

   Seules les lignes des personnes sont conservées : votre jeton de connexion n'est pas
   dans les fichiers téléchargés.
   En cas d'arrêt, relancez avec la page de reprise indiquée dans la console :
   changez DEBUT ci-dessous et recollez le script. */
(async () => {
  const DEBUT = 1;          // première page à récupérer
  const PAR_FICHIER = 20;   // pages par fichier téléchargé
  const PAUSE_MS = [1500, 3000];

  const url = new URL(location.href);
  if (url.searchParams.get("m") !== "LIST_IND") {
    console.error("Ouvrez d'abord une page « Liste de toutes les personnes » (adresse contenant m=LIST_IND).");
    return;
  }
  const arbre = url.pathname.replace(/^\/+|\/+$/g, "") || "arbre";
  const pages = [...document.querySelectorAll('a[href*="m=LIST_IND"]')]
    .map(a => +new URL(a.href, location.href).searchParams.get("pg")).filter(n => n > 0);
  const derniere = Math.max(DEBUT, ...pages);
  console.log(`Arbre « ${arbre} » : pages ${DEBUT} à ${derniere} (au moins).`);

  const ENTREE = /<li>\s*(?:<a class="picto-sosa"[^>]*>[\s\S]*?<\/a>\s*)?<a href="([^"]+)">[\s\S]*?<\/li>/g;
  const extraire = texte => [...texte.matchAll(ENTREE)]
    .filter(m => { const q = new URLSearchParams(m[1].replace(/&amp;/g, "&").split("?")[1] || "");
                   return q.has("n") && q.has("p") && !q.has("m"); })
    .map(m => m[0]);
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const telecharger = (nom, lignes) => {
    const html = `<!DOCTYPE html><meta charset="utf-8"><title>${nom}</title><ul>\n${lignes.join("\n")}\n</ul>\n`;
    const a = Object.assign(document.createElement("a"),
      { href: URL.createObjectURL(new Blob([html], { type: "text/html" })), download: nom });
    document.body.append(a); a.click(); a.remove();
  };
  const nomFichier = (a, b) => `${arbre}_liste_p${String(a).padStart(3, "0")}-${String(b).padStart(3, "0")}.html`;

  let lot = [], lotDebut = DEBUT, total = 0, premierePrec = null;
  for (let pg = DEBUT; ; pg++) {
    url.searchParams.set("pg", pg);
    let lignes = null;
    for (let essai = 1; essai <= 3 && lignes === null; essai++) {
      try {
        const r = await fetch(url, { credentials: "include" });
        const t = await r.text();
        if (!r.ok || /challenge-platform|cf-chl|Just a moment/i.test(t) && !t.includes("LIST_IND"))
          throw new Error(`réponse ${r.status}`);
        lignes = extraire(t);
      } catch (e) {
        console.warn(`Page ${pg}, essai ${essai} : ${e.message}`);
        await pause(5000 * essai);
      }
    }
    if (lignes === null) {
      if (lot.length) telecharger(nomFichier(lotDebut, pg - 1), lot);
      console.error(`Arrêt à la page ${pg}. Rechargez la page Geneanet, puis relancez avec DEBUT = ${pg}.`);
      return;
    }
    const fin = !lignes.length || lignes[0] === premierePrec;
    if (!fin) {
      premierePrec = lignes[0];
      lot.push(...lignes); total += lignes.length;
      console.log(`Page ${pg}/${derniere} : ${lignes.length} personnes (total ${total})`);
      document.title = `${pg}/${derniere} — ${total} personnes`;
    }
    if (lot.length && (fin || (pg - lotDebut + 1) >= PAR_FICHIER)) {
      telecharger(nomFichier(lotDebut, fin ? pg - 1 : pg), lot);
      lot = []; lotDebut = pg + 1;
    }
    if (fin) break;
    await pause(PAUSE_MS[0] + Math.random() * (PAUSE_MS[1] - PAUSE_MS[0]));
  }
  console.log(`Terminé : ${total} personnes. Mettez les fichiers téléchargés dans un dossier « pages », puis :\n` +
              `python statistiques/geneanet_liste.py pages --sortie resultat`);
  document.title = `Terminé — ${total} personnes`;
})();
