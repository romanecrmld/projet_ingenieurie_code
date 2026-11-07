// Page « Tableau de bord » : graphiques construits à la main en HTML et SVG, sans bibliothèque externe.
// Règles suivies (compétence dataviz) : une seule rangée de filtres au-dessus de tout ; un seul chiffre phare ; classement
// horizontal pour comparer, courbe pour le temps, barre segmentée pour une répartition ; une infobulle sur chaque
// graphique et une version en tableau ; la couleur suit le statut et ne change jamais selon le rang ; le texte n'est
// jamais de la couleur des données. Les titres et noms viennent de tiers : tout passe par textContent.
'use strict';

(function () {
  const C = window.Conflits;
  const SVG = 'http://www.w3.org/2000/svg';

  const etat = {
    donnees: { evenements: [] },
    presse: null,
    filtres: { pertinence: 'pertinent', statut: 'tous', heures: 24 },
    tableau: {},                                                     // carte -> true si elle est en vue tableau
  };

  // ------------------------------------------------------------------ outils
  const OPTIONS = {
    pertinence: { titre: 'Pertinence', choix: [['pertinent', 'Pertinents'], ['tous', 'Avec « à vérifier »']] },
    statut: { titre: 'Validation', choix: [['tous', 'Tous'], ['corrobore', 'Corroborés'], ['confirme', 'Confirmés'], ['non_verifie', 'Non vérifiés']] },
    heures: { titre: 'Période', choix: [[6, '6 h'], [12, '12 h'], [24, '24 h']] },
  };

  function svg(nom, attributs, classe) {
    const n = document.createElementNS(SVG, nom);
    for (const [k, v] of Object.entries(attributs || {})) n.setAttribute(k, v);
    if (classe) n.setAttribute('class', classe);
    return n;
  }

  // Infobulle unique : la valeur d'abord, le libellé ensuite
  const bulle = C.element('div', null, 'infobulle');
  bulle.hidden = true;
  bulle.setAttribute('role', 'tooltip');
  const bulleValeur = C.element('div', null, 't-valeur');
  const bulleLibelle = C.element('div', null, 't-libelle');
  bulle.append(bulleValeur, bulleLibelle);
  document.body.appendChild(bulle);

  function montrer(x, y, valeur, libelle) {
    bulleValeur.textContent = valeur;
    bulleLibelle.textContent = libelle;
    bulle.hidden = false;
    const l = bulle.offsetWidth, h = bulle.offsetHeight;
    bulle.style.left = `${Math.max(8, Math.min(x + 14, window.innerWidth - l - 8))}px`;
    bulle.style.top = `${Math.max(8, Math.min(y + 14, window.innerHeight - h - 8))}px`;
  }
  const cacher = () => { bulle.hidden = true; };

  function liaisonInfobulle(noeud, valeur, libelle) {
    noeud.addEventListener('pointermove', ev => montrer(ev.clientX, ev.clientY, valeur, libelle));
    noeud.addEventListener('pointerleave', cacher);
    noeud.addEventListener('focus', () => { const r = noeud.getBoundingClientRect(); montrer(r.left + 24, r.top, valeur, libelle); });
    noeud.addEventListener('blur', cacher);
  }

  function tableau(colonnes, lignes) {
    const enveloppe = C.element('div', null, 'defilement');
    const t = C.element('table', null, 'tableau');
    const tete = C.element('tr');
    colonnes.forEach(c => { const th = C.element('th', c.titre, c.num ? 'num' : ''); th.scope = 'col'; tete.appendChild(th); });
    t.appendChild(C.element('thead')).appendChild(tete);
    const corps = C.element('tbody');
    for (const ligne of lignes) {
      const tr = C.element('tr');
      ligne.forEach((v, i) => {
        const td = C.element('td', null, colonnes[i].num ? 'num' : '');
        if (v instanceof Node) td.appendChild(v); else td.textContent = v;
        tr.appendChild(td);
      });
      corps.appendChild(tr);
    }
    t.appendChild(corps);
    enveloppe.appendChild(t);
    return enveloppe;
  }

  // Une carte de graphique : titre, sous-titre, bouton « tableau », corps (graphique ou tableau)
  function carte(id, titre, sous, rendreGraphique, colonnes, lignes) {
    const racine = document.getElementById(id);
    racine.replaceChildren();
    const entete = C.element('header');
    const texte = C.element('div');
    texte.append(C.element('h2', titre), C.element('div', sous, 'sous'));
    entete.appendChild(texte);
    if (colonnes && lignes && lignes.length) {
      const b = C.element('button', etat.tableau[id] ? 'Voir le graphique' : 'Voir en tableau', 'bascule');
      b.type = 'button';
      b.setAttribute('aria-pressed', String(!!etat.tableau[id]));
      b.addEventListener('click', () => { etat.tableau[id] = !etat.tableau[id]; rendre(); });
      entete.appendChild(b);
    }
    racine.appendChild(entete);
    const corps = C.element('div');
    racine.appendChild(corps);
    if (!lignes || !lignes.length) corps.appendChild(C.element('div', 'Aucun évènement avec ces filtres.', 'vide'));
    else if (etat.tableau[id]) corps.appendChild(tableau(colonnes, lignes));
    else rendreGraphique(corps);
    return corps;
  }

  // ------------------------------------------------------------------ données filtrées
  function filtrer() {
    const f = etat.filtres;
    const tous = etat.donnees.evenements;
    const dernier = tous.reduce((m, e) => { const d = C.heureDetection(e); return d && d > m ? d : m; }, new Date(0));
    const debut = new Date(dernier.getTime() - f.heures * 3600 * 1000);
    return tous.filter(e => {
      if (f.pertinence === 'pertinent' && e.pertinence !== 'pertinent') return false;
      if (f.statut !== 'tous' && e.statut !== f.statut) return false;
      const d = C.heureDetection(e);
      return d && d >= debut;
    }).map(e => ({ e, d: C.heureDetection(e) }));
  }

  function compter(liste, cle) {
    const c = new Map();
    for (const { e } of liste) { const k = e[cle]; if (k) c.set(k, (c.get(k) || 0) + 1); }
    return [...c.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0]), 'fr'));
  }

  // ------------------------------------------------------------------ filtres (une seule rangée)
  function monterFiltres() {
    const racine = document.getElementById('filtres');
    racine.replaceChildren();
    for (const [cle, def] of Object.entries(OPTIONS)) {
      const groupe = C.element('div', null, 'filtre');
      groupe.appendChild(C.element('span', def.titre));
      const seg = C.element('div', null, 'segments');
      seg.setAttribute('role', 'group');
      seg.setAttribute('aria-label', def.titre);
      for (const [valeur, texte] of def.choix) {
        const b = C.element('button', texte);
        b.type = 'button';
        b.setAttribute('aria-pressed', String(etat.filtres[cle] === valeur));
        b.addEventListener('click', () => { etat.filtres[cle] = valeur; monterFiltres(); rendre(); });
        seg.appendChild(b);
      }
      groupe.appendChild(seg);
      racine.appendChild(groupe);
    }
  }

  // ------------------------------------------------------------------ graphiques
  function classement(corps, lignes, total, unite) {
    const max = Math.max(...lignes.map(l => l[1]), 1);
    const liste = C.element('div', null, 'classement');
    for (const [nom, n] of lignes) {
      const part = total ? ` · ${C.pourcent(n, total)} % du total` : '';
      const ligne = C.element('div', null, 'ligne-classement');
      ligne.tabIndex = 0;
      ligne.setAttribute('role', 'img');
      ligne.setAttribute('aria-label', `${nom} : ${n} ${unite}`);
      const piste = C.element('div', null, 'piste');
      const barre = C.element('div', null, 'barre');
      barre.style.setProperty('--w', String((100 * n) / max));
      piste.append(barre, C.element('span', C.formater(n), 'val'));
      ligne.append(C.element('div', nom, 'nom'), piste);
      liaisonInfobulle(ligne, `${C.formater(n)} ${unite}`, `${nom}${part}`);
      liste.appendChild(ligne);
    }
    corps.appendChild(liste);
  }

  function echelle(v) {
    const brut = Math.max(v, 1) / 4;
    const e = Math.pow(10, Math.floor(Math.log10(brut)));
    const pas = [1, 2, 5, 10].map(m => m * e).find(p => p >= brut);
    const max = Math.max(pas * Math.ceil(v / pas), pas);
    const graduations = [];
    for (let t = 0; t <= max + 1e-9; t += pas) graduations.push(t);
    return { max, graduations };
  }

  function courbe(corps, points) {
    const L = 560, H = 290, g = 34, d = 14, h = 12, b = 28;           // largeur, hauteur, marges
    const { max, graduations } = echelle(Math.max(...points.map(p => p.n)));
    const x = i => g + (points.length === 1 ? (L - g - d) / 2 : (i * (L - g - d)) / (points.length - 1));
    const y = v => h + (H - h - b) * (1 - v / max);
    const racine = C.element('div', null, 'courbe');
    const s = svg('svg', { viewBox: `0 0 ${L} ${H}`, role: 'img', 'aria-label': 'Évènements par heure' });

    for (const t of graduations) {
      s.appendChild(svg('line', { x1: g, x2: L - d, y1: y(t), y2: y(t) }, t === 0 ? 'axe-trait' : 'grille-trait'));
      const e = svg('text', { x: g - 8, y: y(t) + 4, 'text-anchor': 'end' }, 'etiquette');
      e.textContent = C.formater(t);
      s.appendChild(e);
    }
    const pas = points.length > 16 ? 4 : 2;
    points.forEach((p, i) => {
      if (i % pas !== 0 && i !== points.length - 1) return;
      const e = svg('text', { x: x(i), y: H - 8, 'text-anchor': 'middle' }, 'etiquette');
      e.textContent = p.date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
      s.appendChild(e);
    });

    const trace = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.n).toFixed(1)}`).join(' ');
    s.appendChild(svg('path', { d: `${trace} L${x(points.length - 1).toFixed(1)},${y(0)} L${x(0).toFixed(1)},${y(0)} Z` }, 'zone'));
    s.appendChild(svg('path', { d: trace }, 'ligne'));
    const dernier = points[points.length - 1];
    s.appendChild(svg('circle', { cx: x(points.length - 1), cy: y(dernier.n), r: 4 }, 'point'));

    // Survol : le repère vertical suit le pointeur et se cale sur l'heure la plus proche
    const repere = svg('line', { y1: h, y2: H - b }, 'repere');
    const pointSurvol = svg('circle', { r: 4.5 }, 'point');
    repere.style.display = 'none';
    pointSurvol.style.display = 'none';
    s.append(repere, pointSurvol);
    const zone = svg('rect', { x: g, y: h, width: L - g - d, height: H - h - b, tabindex: 0 }, 'zone-survol');
    zone.setAttribute('role', 'img');
    zone.setAttribute('aria-label', 'Évènements par heure : flèches gauche et droite pour parcourir');
    function viser(i) {
      const p = points[i];
      repere.setAttribute('x1', x(i)); repere.setAttribute('x2', x(i));
      pointSurvol.setAttribute('cx', x(i)); pointSurvol.setAttribute('cy', y(p.n));
      repere.style.display = ''; pointSurvol.style.display = '';
      const r = zone.getBoundingClientRect();
      return [r.left + (x(i) - g) * (r.width / (L - g - d)), r.top + 10, p];
    }
    function indexProche(ev) {
      const r = zone.getBoundingClientRect();
      const t = Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width));
      return Math.round(t * (points.length - 1));
    }
    const texte = p => [`${C.formater(p.n)} évènement${p.n > 1 ? 's' : ''}`,
      p.date.toLocaleString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })];
    zone.addEventListener('pointermove', ev => {
      const i = indexProche(ev);
      const [, , p] = viser(i);
      montrer(ev.clientX, ev.clientY, ...texte(p));
    });
    const sortir = () => { repere.style.display = 'none'; pointSurvol.style.display = 'none'; cacher(); };
    zone.addEventListener('pointerleave', sortir);
    let courant = points.length - 1;
    zone.addEventListener('focus', () => { const [px, py, p] = viser(courant); montrer(px, py, ...texte(p)); });
    zone.addEventListener('blur', sortir);
    zone.addEventListener('keydown', ev => {
      if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
      ev.preventDefault();
      courant = Math.max(0, Math.min(points.length - 1, courant + (ev.key === 'ArrowLeft' ? -1 : 1)));
      const [px, py, p] = viser(courant);
      montrer(px, py, ...texte(p));
    });
    s.appendChild(zone);
    racine.appendChild(s);
    corps.appendChild(racine);
  }

  function barreSegmentee(corps, parts, total) {
    const barre = C.element('div', null, 'segmentee');
    barre.setAttribute('role', 'img');
    barre.setAttribute('aria-label', parts.map(p => `${C.STATUTS[p.cle].libelle} : ${p.n}`).join(' ; '));
    for (const p of parts) {
      if (p.n === 0) continue;                                        // une part nulle ne dessine rien
      const pct = C.pourcent(p.n, total);
      const part = C.element('div', pct >= 14 ? `${pct} %` : '', `part ${C.STATUTS[p.cle].classe}`);
      part.style.flex = `${p.n} 1 0`;
      part.tabIndex = 0;
      liaisonInfobulle(part, `${C.formater(p.n)} évènements`, `${C.STATUTS[p.cle].libelle} · ${pct} % · ${C.STATUTS[p.cle].description}`);
      barre.appendChild(part);
    }
    corps.appendChild(barre);
    const legende = C.element('div', null, 'legende-liste');
    for (const p of parts) legende.appendChild(C.element('span', C.STATUTS[p.cle].libelle, `cle ${C.STATUTS[p.cle].classe}`));
    corps.appendChild(legende);
    // Définitions (texte seulement : les chiffres sont sur la barre et dans l'infobulle)
    const defs = C.element('dl', null, 'definitions');
    for (const p of parts) {
      const s = C.STATUTS[p.cle];
      defs.appendChild(C.element('dt', s.libelle, `pastille-statut ${s.classe}`));
      defs.appendChild(C.element('dd', s.description));
    }
    corps.appendChild(defs);
  }

  // ------------------------------------------------------------------ rendu de la page
  function rendre() {
    const liste = filtrer();
    const n = liste.length;
    const pays = compter(liste, 'pays_nom');
    const valides = liste.filter(({ e }) => e.statut !== 'non_verifie').length;
    const reloc = liste.filter(({ e }) => e.relocalise).length;
    const moyenne = n ? liste.reduce((s, { e }) => s + e.score, 0) / n : 0;

    // Chiffre phare (un seul) et tuiles
    document.getElementById('phare-valeur').textContent = C.formater(n);
    document.getElementById('phare-legende').textContent =
      `évènement${n > 1 ? 's' : ''} sur ${etat.filtres.heures} h, dans ${C.formater(pays.length)} pays`;
    const kpis = document.getElementById('kpis');
    kpis.replaceChildren();
    for (const [libelle, valeur, detail] of [
      ['Pays touchés', C.formater(pays.length), pays.length ? `en tête : ${pays[0][0]}` : 'aucun'],
      ['Corroborés ou confirmés', C.formater(valides), `${C.pourcent(valides, n)} % des évènements`],
      ['Score moyen', n ? moyenne.toFixed(1).replace('.', ',') : '–', 'sur 100'],
      ['Lieux corrigés', C.formater(reloc), 'déplacés depuis les États-Unis'],
    ]) {
      const t = C.element('div', null, 'carte-graphique tuile');
      t.append(C.element('div', libelle, 'libelle'), C.element('div', valeur, 'valeur'), C.element('div', detail, 'detail'));
      kpis.appendChild(t);
    }

    // Où ? (classement des 10 premiers pays)
    const top = pays.slice(0, 10);
    carte('g-pays', 'Où ?', `Les ${top.length} pays les plus cités`, corps => classement(corps, top, n, 'évènements'),
      [{ titre: 'Pays' }, { titre: 'Évènements', num: true }, { titre: 'Part', num: true }],
      top.map(([nom, v]) => [nom, C.formater(v), `${C.pourcent(v, n)} %`]));

    // Quand ? (évènements par heure)
    const heure = 3600 * 1000;
    const parHeure = new Map();
    for (const { d } of liste) { const k = Math.floor(d.getTime() / heure) * heure; parHeure.set(k, (parHeure.get(k) || 0) + 1); }
    let points = [];
    if (parHeure.size) {
      const cles = [...parHeure.keys()];
      const fin = Math.max(...cles);
      for (let t = fin - (etat.filtres.heures - 1) * heure; t <= fin; t += heure) points.push({ date: new Date(t), n: parHeure.get(t) || 0 });
    }
    carte('g-temps', 'Quand ?', 'Évènements détectés par heure (heure locale)', corps => courbe(corps, points),
      [{ titre: 'Heure' }, { titre: 'Évènements', num: true }],
      points.map(p => [p.date.toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }), C.formater(p.n)]));

    // Fiabilité (répartition par statut)
    const parts = Object.keys(C.STATUTS).map(cle => ({ cle, n: liste.filter(({ e }) => e.statut === cle).length }))
      .sort((a, b) => ['corrobore', 'confirme', 'non_verifie'].indexOf(a.cle) - ['corrobore', 'confirme', 'non_verifie'].indexOf(b.cle));
    carte('g-statut', 'Fiabilité', 'Combien d\'évènements sont recoupés par plusieurs sources', corps => barreSegmentee(corps, parts, n),
      [{ titre: 'Statut' }, { titre: 'Évènements', num: true }, { titre: 'Part', num: true }, { titre: 'Définition' }],
      n ? parts.map(p => [C.STATUTS[p.cle].libelle, C.formater(p.n), `${C.pourcent(p.n, n)} %`, C.STATUTS[p.cle].description]) : []);

    // Sites les plus cités
    const sites = compter(liste, 'domaine').slice(0, 8);
    carte('g-sites', 'Sources', `Les ${sites.length} sites qui publient le plus`, corps => classement(corps, sites, n, 'évènements'),
      [{ titre: 'Site' }, { titre: 'Évènements', num: true }, { titre: 'Part', num: true }],
      sites.map(([nom, v]) => [nom, C.formater(v), `${C.pourcent(v, n)} %`]));

    // Dans la presse (API GDELT), indépendant des filtres
    rendrePresse();

    // Liste des évènements les mieux notés
    const meilleurs = [...liste].sort((a, b) => b.e.score - a.e.score || b.d - a.d).slice(0, 25);
    const racine = document.getElementById('g-liste');
    racine.replaceChildren();
    const entete = C.element('header');
    const texte = C.element('div');
    texte.append(C.element('h2', 'Évènements les mieux notés'), C.element('div', `${meilleurs.length} sur ${C.formater(n)}, classés par score`, 'sous'));
    entete.appendChild(texte);
    racine.appendChild(entete);
    if (!meilleurs.length) racine.appendChild(C.element('div', 'Aucun évènement avec ces filtres.', 'vide'));
    else racine.appendChild(tableau(
      [{ titre: 'Score', num: true }, { titre: 'Évènement' }, { titre: 'Pays' }, { titre: 'Date' }, { titre: 'Validation' }, { titre: 'Sources 48 h', num: true }],
      meilleurs.map(({ e }) => [e.score.toFixed(1).replace('.', ','), C.lien(C.capitaliser(e.titre || e.lieu), e.source), e.pays_nom || '',
        C.dateLisible(e.date), C.pastilleStatut(e.statut), String(e.sources_48h)])));

    C.afficherMaj(etat.donnees);
  }

  function rendrePresse() {
    const p = etat.presse;
    const racine = document.getElementById('g-presse');
    racine.replaceChildren();
    const entete = C.element('header');
    const texte = C.element('div');
    texte.append(C.element('h2', 'Dans la presse'),
      C.element('div', 'Réponse de l\'API publique de GDELT : articles des dernières 24 h sur des conflits armés (indépendant des filtres)', 'sous'));
    entete.appendChild(texte);
    racine.appendChild(entete);
    if (!p || !p.disponible) {
      racine.appendChild(C.element('div', 'Service de presse indisponible' + (p && p.raison ? ` (${p.raison}). La page garde la dernière réponse connue quand il y en a une.` : '.'), 'vide'));
      return;
    }
    const grille = C.element('div', null, 'grille deux');
    const gauche = C.element('div');
    gauche.appendChild(C.element('div', `${C.formater(p.articles)}${p.plafonne ? '+' : ''}`, 'valeur phare-mini'));
    gauche.appendChild(C.element('div', `articles · interrogé à ${C.heureLocale(p.interroge_a)}`, 'sous'));
    if ((p.domaines || []).length) {
      const sites = C.element('div');
      sites.style.marginTop = '14px';
      classement(sites, p.domaines.map(d => [d[0], d[1]]), p.articles, 'articles');
      gauche.appendChild(sites);
    }
    const droite = C.element('div');
    droite.appendChild(C.element('div', 'Derniers titres', 'sous'));
    const ul = C.element('ul');
    ul.className = 'titres-presse';
    for (const a of (p.recents || [])) {
      const li = C.element('li');
      li.appendChild(C.lien(a.titre || a.domaine, a.url));
      li.appendChild(C.element('span', ` — ${a.domaine}`, 'sous'));
      ul.appendChild(li);
    }
    droite.appendChild(ul);
    grille.append(gauche, droite);
    racine.appendChild(grille);
  }

  // ------------------------------------------------------------------ chargement
  async function charger() {
    const contenu = document.getElementById('contenu');
    contenu.classList.add('rafraichit');                              // on garde l'affichage, légèrement estompé
    const [conflits, presse] = await Promise.all([
      C.lireJson('conflits.json').catch(err => ({ erreur: err })),
      C.lireJson('presse.json').catch(() => null),
    ]);
    contenu.classList.remove('rafraichit');
    etat.presse = presse;
    if (conflits.erreur) {
      document.getElementById('phare-legende').textContent = `Données indisponibles (${conflits.erreur.message}). Nouvel essai dans une minute.`;
      return;
    }
    etat.donnees = conflits;
    rendre();
  }

  C.entete('tableau');
  monterFiltres();
  charger();
  setInterval(charger, 60 * 1000);
})();
