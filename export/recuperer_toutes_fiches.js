/* Télécharge la fiche de CHAQUE personne d'un arbre Geneanet : dates complètes, lieux,
   professions, parents, unions, enfants, notes et sources.

   Mode d'emploi :
   1. Ouvrez n'importe quelle page de l'arbre sur Geneanet (adresse du type
      https://gw.geneanet.org/NOM_DE_L_ARBRE?…). Connectez-vous si l'arbre l'exige.
   2. F12 → onglet « Console » (Chrome peut demander de taper « allow pasting »).
   3. Collez tout ce fichier, Entrée. Acceptez les téléchargements multiples.

   Déroulement :
   - le script lit d'abord la « Liste de toutes les personnes » pour connaître toutes les fiches ;
   - puis il charge les fiches une à une (pause de 1,5 à 3 s) et télécharge un fichier toutes les
     500 fiches : « NOM_DE_L_ARBRE_fiches_00001-00500.html », etc. ;
   - comptez environ 2,5 s par fiche : 1 000 fiches ≈ 45 min, 10 000 ≈ 7 h, 70 000 ≈ 2 jours.

   Reprise automatique : la progression est gardée dans le navigateur. Si l'onglet est fermé, la
   connexion coupée ou Geneanet bloque, rouvrez une page de l'arbre et recollez le script : il
   reprend là où il s'était arrêté (même le lendemain, dans le même navigateur).
   Pour l'arrêter proprement : tapez  geneanetStop = true  dans la console (le lot en cours est téléchargé).
   Pour tout recommencer : mettez RECOMMENCER à true ci-dessous.

   Seul le contenu des fiches est conservé : votre jeton de connexion n'est pas dans les fichiers.
   Ensuite :  python base/creer_base.py pages --fiches fiches --sortie resultat  */
(async () => {
  const PAR_FICHIER = 500;          // fiches par fichier téléchargé
  const PAUSE_MS = [1500, 3000];    // pause aléatoire entre deux requêtes
  const RECOMMENCER = false;        // true : oublie la progression enregistrée et repart de zéro

  const arbre = location.pathname.split("/").filter(Boolean)[0];
  if (!/(^|\.)geneanet\.org$/.test(location.hostname) || !arbre) {
    console.error("Ouvrez d'abord une page de l'arbre sur Geneanet (adresse du type https://gw.geneanet.org/NOM_DE_L_ARBRE?…).");
    return;
  }
  if (window.geneanetEnCours) { console.warn("Le script tourne déjà dans cet onglet."); return; }
  window.geneanetEnCours = true;
  window.geneanetStop = false;
  const CLE = `geneanet_fiches_${arbre}`;
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const attendre = () => pause(PAUSE_MS[0] + Math.random() * (PAUSE_MS[1] - PAUSE_MS[0]));
  const enc = s => encodeURIComponent(s).replace(/%20/g, "+");
  const bloque = (r, t) => !r.ok || (/challenge-platform|cf-chl|Just a moment/i.test(t) && !/id="perso"|m=LIST_IND/.test(t));
  const sauver = etat => { try { localStorage.setItem(CLE, JSON.stringify(etat)); } catch (e) { console.warn("Progression non enregistrée :", e.message); } };
  const fin = () => { window.geneanetEnCours = false; };

  async function charger(url) {
    for (let essai = 1; essai <= 4; essai++) {
      try {
        const r = await fetch(url, { credentials: "include" });
        const t = await r.text();
        if (bloque(r, t)) throw new Error(`réponse ${r.status}${r.status === 429 ? " (trop de requêtes)" : ""}`);
        return t;
      } catch (e) {
        console.warn(`Essai ${essai}/4 : ${e.message}`);
        await pause(10000 * essai * essai);            // 10 s, 40 s, 90 s, 160 s
      }
    }
    return null;
  }

  // 1. Progression enregistrée, ou lecture de la liste de toutes les personnes.
  let etat = null;
  if (RECOMMENCER) localStorage.removeItem(CLE);
  try { etat = JSON.parse(localStorage.getItem(CLE)); } catch (e) { etat = null; }
  if (etat && etat.liste && etat.liste.length) {
    console.log(`Reprise : ${etat.suivant}/${etat.liste.length} fiches déjà récupérées.`);
  } else {
    console.log("Lecture de la liste de toutes les personnes…");
    const liste = [], vues = new Set();
    let premiere = null;
    for (let pg = 1; ; pg++) {
      const t = await charger(`/${arbre}?lang=fr&m=LIST_IND&sz=500&pg=${pg}`);
      if (t === null) { console.error(`Geneanet ne répond plus (liste, page ${pg}). Rechargez la page puis recollez le script.`); return fin(); }
      const doc = new DOMParser().parseFromString(t, "text/html");
      const cles = [...doc.querySelectorAll("li > a[href]")]
        .map(a => new URLSearchParams((a.getAttribute("href").split("?")[1] || "").replace(/&amp;/g, "&")))
        .filter(q => q.has("n") && q.has("p") && !q.has("m"))
        .map(q => [q.get("p"), q.get("n"), q.get("oc") || "0"]);
      if (!cles.length || cles[0].join("|") === premiere) break;
      premiere = cles[0].join("|");
      for (const c of cles) { const k = c.join("|"); if (!vues.has(k)) { vues.add(k); liste.push(c); } }
      console.log(`Liste, page ${pg} : ${liste.length} personnes`);
      document.title = `Liste p. ${pg} — ${liste.length} personnes`;
      await attendre();
    }
    if (!liste.length) { console.error("Aucune personne trouvée dans la liste de l'arbre."); return fin(); }
    etat = { arbre, liste, suivant: 0, vides: 0, debut: new Date().toISOString() };
    sauver(etat);
  }
  const total = etat.liste.length;
  const reste = total - etat.suivant;
  console.log(`${total} fiches au total, ${reste} à récupérer : environ ${reste * 2.5 / 3600 >= 1 ? (reste * 2.5 / 3600).toFixed(1) + " h" : Math.max(1, Math.round(reste * 2.5 / 60)) + " min"}.`);

  // 2. Les fiches.
  const RETIRER = "script,style,noscript,img,link,iframe,svg,video,audio,#block-media,.sys-link-gw,#sysdatas,.reveal-modal,.more_infos,.action-buttons,gw-individual-anomalies";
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
  const num = i => String(i + 1).padStart(String(total).length < 5 ? 5 : String(total).length, "0");

  let lot = [], lotDebut = etat.suivant;
  const t0 = Date.now();
  const vider = dernier => {
    if (!lot.length) return;
    telecharger(`${arbre}_fiches_${num(lotDebut)}-${num(dernier)}.html`, lot);
    etat.suivant = dernier + 1;               // la progression n'avance qu'une fois le lot téléchargé
    sauver(etat);
    lot = []; lotDebut = dernier + 1;
  };
  for (let i = etat.suivant; i < total; i++) {
    if (window.geneanetStop) {
      vider(i - 1);
      console.log(`Arrêt demandé : ${i}/${total} fiches récupérées. Recollez le script pour reprendre.`);
      return fin();
    }
    const [p, n, oc] = etat.liste[i];
    const t = await charger(`/${arbre}?lang=fr&n=${enc(n)}&oc=${oc}&p=${enc(p)}`);
    if (t === null) {
      vider(i - 1);
      console.error(`Geneanet ne répond plus (fiche ${i + 1}/${total}). Rechargez la page (validez la vérification si elle s'affiche), puis recollez le script : il reprendra ici.`);
      return fin();
    }
    const doc = new DOMParser().parseFromString(t, "text/html");
    const art = document.createElement("article");
    Object.assign(art.dataset, { p, n, oc: String(oc) });
    const ld = doc.querySelector('script[type="application/ld+json"]');
    if (ld) { const pre = document.createElement("pre"); pre.className = "ld"; pre.textContent = ld.textContent; art.append(pre); }
    const perso = doc.querySelector("#perso");
    if (perso) { const d = document.createElement("div"); d.className = "perso"; d.innerHTML = nettoyer(perso); art.append(d); }
    else { art.dataset.vide = "1"; etat.vides++; }
    lot.push(art.outerHTML);
    if ((i + 1) % 25 === 0 || i === total - 1) {
      const faites = i + 1 - (total - reste), vitesse = (Date.now() - t0) / 1000 / faites;
      const restant = (total - i - 1) * vitesse / 3600;
      console.log(`Fiche ${i + 1}/${total} (${(100 * (i + 1) / total).toFixed(1)} %) — encore ${restant >= 1 ? restant.toFixed(1) + " h" : Math.max(1, Math.round(restant * 60)) + " min"}` +
                  (etat.vides ? ` — ${etat.vides} fiches masquées ou vides` : ""));
      document.title = `${(100 * (i + 1) / total).toFixed(1)} % — ${i + 1}/${total} fiches`;
    }
    if (lot.length >= PAR_FICHIER || i === total - 1) vider(i);
    await attendre();
  }
  console.log(`Terminé : ${total} fiches${etat.vides ? ` (${etat.vides} masquées ou vides)` : ""}.\n` +
              `Mettez les fichiers « ${arbre}_fiches_… » dans un dossier « fiches », puis :\n` +
              `python base/creer_base.py pages --fiches fiches --sortie resultat`);
  document.title = "Terminé — toutes les fiches récupérées";
  localStorage.removeItem(CLE);
  fin();
})();
