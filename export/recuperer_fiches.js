/* Récupère les fiches individuelles d'un arbre Geneanet (dates complètes, lieux, mariages,
   professions, notes, sources).

   Mode d'emploi :
   1. Ouvrez n'importe quelle page de l'arbre sur Geneanet, par exemple sa page d'accueil.
   2. F12, onglet « Console » (ou Sources > Snippets), collez tout ce fichier, Entrée.
   3. Un fichier est téléchargé toutes les 200 fiches (« NOM_DE_L_ARBRE_fiches_00001-00200.html »…).

   La liste des fiches est mise dans le script par export/preparer_fiches.py (LISTE ci-dessous).
   Pour TOUTES les fiches de l'arbre, utilisez plutôt recuperer_toutes_fiches.js (reprise automatique).
   Seul le contenu de la fiche est conservé : votre jeton de connexion n'est pas dans les fichiers.
   En cas d'arrêt, relancez avec DEBUT égal au numéro indiqué dans la console. */
(async () => {
  const DEBUT = 0;            // numéro de la première fiche à récupérer (reprise)
  const PAR_FICHIER = 200;    // fiches par fichier téléchargé
  const PAUSE_MS = [1500, 3000];
  const LISTE = /*__LISTE__*/[];   // [prénom, nom, occurrence] tels que dans les adresses Geneanet

  const arbre = location.pathname.split("/").filter(Boolean)[0];
  if (!/(^|\.)geneanet\.org$/.test(location.hostname) || !arbre) {
    console.error("Ouvrez d'abord une page de l'arbre sur Geneanet (adresse du type https://gw.geneanet.org/NOM_DE_L_ARBRE?…).");
    return;
  }
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const attendre = () => pause(PAUSE_MS[0] + Math.random() * (PAUSE_MS[1] - PAUSE_MS[0]));
  const enc = s => encodeURIComponent(s).replace(/%20/g, "+");
  const bloque = (r, t) => !r.ok || (/challenge-platform|cf-chl|Just a moment/i.test(t) && !/id="perso"|m=LIST_IND/.test(t));

  async function charger(url) {
    for (let essai = 1; essai <= 3; essai++) {
      try {
        const r = await fetch(url, { credentials: "include" });
        const t = await r.text();
        if (bloque(r, t)) throw new Error(`réponse ${r.status}`);
        return t;
      } catch (e) {
        console.warn(`${url} — essai ${essai} : ${e.message}`);
        await pause(5000 * essai);
      }
    }
    return null;
  }

  let liste = LISTE;
  if (!liste.length) {
    console.log("Aucune liste fournie : lecture de la liste de toutes les personnes…");
    const vues = new Set();
    let premiere = null;
    for (let pg = 1; ; pg++) {
      const t = await charger(`/${arbre}?lang=fr&m=LIST_IND&sz=500&pg=${pg}`);
      if (t === null) { console.error(`Arrêt pendant la lecture de la liste (page ${pg}). Rechargez puis relancez.`); return; }
      const doc = new DOMParser().parseFromString(t, "text/html");
      const cles = [...doc.querySelectorAll("li > a[href]")].map(a => new URLSearchParams(a.getAttribute("href").split("?")[1] || ""))
        .filter(q => q.has("n") && q.has("p") && !q.has("m")).map(q => [q.get("p"), q.get("n"), q.get("oc") || "0"]);
      if (!cles.length || cles[0].join("|") === premiere) break;
      premiere = cles[0].join("|");
      for (const c of cles) if (!vues.has(c.join("|"))) { vues.add(c.join("|")); liste.push(c); }
      console.log(`Liste page ${pg} : ${liste.length} personnes`);
      await attendre();
    }
  }
  console.log(`${liste.length} fiches à récupérer, à partir du n° ${DEBUT}. Durée estimée : ${Math.round((liste.length - DEBUT) * 2.6 / 60)} min.`);

  const RETIRER = "script,style,noscript,img,link,iframe,#block-media,.sys-link-gw,#sysdatas,.reveal-modal,.more_infos,.action-buttons,gw-individual-anomalies";
  const nettoyer = el => {
    el.querySelectorAll(RETIRER).forEach(x => x.remove());
    for (const x of el.querySelectorAll("*"))
      for (const at of [...x.attributes]) if (at.name !== "href" && at.name !== "class") x.removeAttribute(at.name);
    return el.innerHTML.replace(/\s+/g, " ");
  };
  const telecharger = (nom, articles) => {
    const html = `<!DOCTYPE html><meta charset="utf-8"><title>${nom}</title>\n${articles.join("\n")}\n`;
    const a = Object.assign(document.createElement("a"),
      { href: URL.createObjectURL(new Blob([html], { type: "text/html" })), download: nom });
    document.body.append(a); a.click(); a.remove();
  };
  const num = i => String(i + 1).padStart(5, "0");

  let lot = [], lotDebut = DEBUT, vides = 0;
  for (let i = DEBUT; i < liste.length; i++) {
    const [p, n, oc] = liste[i];
    const t = await charger(`/${arbre}?lang=fr&n=${enc(n)}&oc=${oc}&p=${enc(p)}`);
    if (t === null) {
      if (lot.length) telecharger(`${arbre}_fiches_${num(lotDebut)}-${num(i - 1)}.html`, lot);
      console.error(`Arrêt à la fiche n° ${i}. Rechargez la page Geneanet, puis relancez avec DEBUT = ${i}.`);
      return;
    }
    const doc = new DOMParser().parseFromString(t, "text/html");
    const art = document.createElement("article");
    Object.assign(art.dataset, { p, n, oc: String(oc) });
    const ld = doc.querySelector('script[type="application/ld+json"]');
    if (ld) { const pre = document.createElement("pre"); pre.className = "ld"; pre.textContent = ld.textContent; art.append(pre); }
    const perso = doc.querySelector("#perso");
    if (perso) { const d = document.createElement("div"); d.className = "perso"; d.innerHTML = nettoyer(perso); art.append(d); }
    else { art.dataset.vide = "1"; vides++; }
    lot.push(art.outerHTML);
    if ((i + 1) % 25 === 0 || i === liste.length - 1) {
      console.log(`Fiche ${i + 1}/${liste.length}${vides ? ` (${vides} sans contenu visible)` : ""}`);
      document.title = `${i + 1}/${liste.length} fiches`;
    }
    if (lot.length >= PAR_FICHIER || i === liste.length - 1) {
      telecharger(`${arbre}_fiches_${num(lotDebut)}-${num(i)}.html`, lot);
      lot = []; lotDebut = i + 1;
    }
    await attendre();
  }
  console.log(`Terminé. Mettez les fichiers « ${arbre}_fiches_… » dans un dossier « fiches », puis :\n` +
              `python base/creer_base.py pages --fiches fiches --sortie resultat`);
  document.title = "Terminé — fiches récupérées";
})();
