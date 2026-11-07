// Page « Carte » : lit conflits.json (écrit par python/mise_a_jour.py) et l'affiche avec Leaflet.
// Le code commun (lecture, liens sûrs, couleurs) est dans commun.js. Aucune donnée n'est insérée comme HTML.
'use strict';

(function () {
  const C = window.Conflits;
  const ORDRE = { non_verifie: 0, corrobore: 1, confirme: 2 };      // le plus important est dessiné au-dessus
  const FOND = 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas';

  C.entete('carte');
  // maxBounds : la vue ne dépasse jamais le haut ni le bas du monde (pas de bande vide au-dessus de la carte)
  const carte = L.map('carte', { worldCopyJump: true, zoomControl: false, minZoom: 2,
    maxBounds: [[-85, -540], [85, 540]], maxBoundsViscosity: 1 }).setView([20, 10], 2);
  carte.panInsideBounds(carte.options.maxBounds, { animate: false });
  L.control.zoom({ position: 'bottomleft' }).addTo(carte);

  // Fond gris clair (ou sombre) : les points colorés ressortent mieux que sur l'imagerie satellite
  let fonds = [];
  function poserFond() {
    fonds.forEach(f => carte.removeLayer(f));
    const theme = C.themeActuel() === 'dark' ? 'World_Dark_Gray' : 'World_Light_Gray';
    fonds = [
      L.tileLayer(`${FOND}/${theme}_Base/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 16 }),
      L.tileLayer(`${FOND}/${theme}_Reference/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 16, opacity: 0.9 }),
    ];
    fonds.forEach(f => f.addTo(carte));
    carte.attributionControl.setPrefix('');
    carte.attributionControl.addAttribution('Fond : Esri · Données : GDELT, ACLED, UCDP');
  }
  poserFond();

  const couche = L.layerGroup().addTo(carte);
  const coucheAbsents = L.layerGroup();
  let donnees = { evenements: [] };
  let absents = { evenements: [] };

  function cochees(nom) {
    return new Set([...document.querySelectorAll(`input[name="${nom}"]:checked`)].map(i => i.value));
  }

  function popup(e) {
    const div = C.element('div');
    div.appendChild(C.element('div', C.capitaliser(e.titre || e.lieu), 'popup-titre'));
    div.appendChild(C.element('div', `${e.lieu} · ${C.dateLisible(e.date)}`, 'popup-meta'));
    if (e.acteurs) div.appendChild(C.element('div', e.acteurs, 'popup-meta'));
    const ligne = C.element('div', null, 'popup-ligne');
    ligne.appendChild(C.pastilleStatut(e.statut));
    ligne.appendChild(C.element('span', ` · score ${e.score} · ${e.sources_48h} source(s) en 48 h`, 'popup-meta'));
    div.appendChild(ligne);
    if (e.relocalise) div.appendChild(C.element('div', `Déplacé : GDELT le plaçait à ${e.lieu_gdelt}`, 'popup-meta popup-ligne'));
    const l = C.element('div', null, 'popup-ligne');
    l.appendChild(C.lien(e.domaine || 'source', e.source));
    div.appendChild(l);
    return div;
  }

  function afficher() {
    const statuts = cochees('statut');
    const pertinences = cochees('pertinence');
    const anneau = C.couleur('--surface');                           // anneau de 2 px de la couleur du fond
    const choisis = donnees.evenements.filter(e => pertinences.has(e.pertinence));

    const nombres = {};
    for (const e of choisis) nombres[e.statut] = (nombres[e.statut] || 0) + 1;
    document.querySelectorAll('.nombre[data-statut]').forEach(n => { n.textContent = C.formater(nombres[n.dataset.statut] || 0); });

    couche.clearLayers();
    const visibles = choisis.filter(e => statuts.has(e.statut) && Number.isFinite(e.lat) && Number.isFinite(e.lon))
      .sort((a, b) => ORDRE[a.statut] - ORDRE[b.statut]);
    for (const e of visibles) {
      const couleur = C.couleur(`--c-${e.statut.replace('_', '-')}`) || C.couleur('--c-non-verifie');
      const rayon = (e.statut === 'non_verifie' ? 5 : e.statut === 'corrobore' ? 7 : 8) - (e.pertinence === 'a_verifier' ? 1 : 0);
      L.circleMarker([e.lat, e.lon], { radius: rayon, color: anneau, weight: 2, fillColor: couleur, fillOpacity: 0.9 })
        .bindPopup(() => popup(e), { maxWidth: 300 }).addTo(couche);
    }

    coucheAbsents.clearLayers();
    for (const r of absents.evenements) {
      const lat = Number(r.lat), lon = Number(r.lon);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
      const d = C.element('div');
      d.appendChild(C.element('div', r.acteurs || '', 'popup-titre'));
      d.appendChild(C.element('div', `${String(r.source).toUpperCase()} · ${r.pays || ''} · ${r.date}`, 'popup-meta'));
      d.appendChild(C.element('div', 'Absent des articles indexés par GDELT', 'popup-ligne'));
      L.circleMarker([lat, lon], { radius: 5, color: anneau, weight: 2, fillColor: C.couleur('--texte-2'), fillOpacity: 0.8 })
        .bindPopup(() => d).addTo(coucheAbsents);
    }

    const n = visibles.length;
    document.getElementById('info').textContent =
      `${C.formater(n)} évènement${n > 1 ? 's' : ''} affiché${n > 1 ? 's' : ''} sur ${C.formater(donnees.evenements.length)}` +
      (donnees.references_disponibles ? '' : ' · statut « confirmé » indisponible (pas d\'accès ACLED/UCDP)');
    C.afficherMaj(donnees);
  }

  async function charger() {
    C.lireJson('presse.json').then(p => C.presseCourte(p, document.getElementById('presse-resume'),
      document.getElementById('presse-articles'), 4)).catch(() => C.presseCourte(null,
      document.getElementById('presse-resume'), document.getElementById('presse-articles')));
    try {
      donnees = await C.lireJson('conflits.json');
      absents = await C.lireJson('absents.json').catch(() => ({ evenements: [] }));
      afficher();
    } catch (err) {
      document.getElementById('info').textContent = `Données indisponibles (${err.message}). Nouvel essai dans une minute.`;
    }
  }

  document.querySelectorAll('.panneau input[name]').forEach(i => i.addEventListener('change', afficher));
  document.getElementById('absents').addEventListener('change', ev => {
    if (ev.target.checked) coucheAbsents.addTo(carte); else carte.removeLayer(coucheAbsents);
  });
  document.addEventListener('themechange', () => { poserFond(); afficher(); });   // le fond et les couleurs suivent le thème
  charger();
  setInterval(charger, 60 * 1000);
})();
