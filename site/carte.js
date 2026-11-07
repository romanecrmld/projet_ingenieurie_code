// Carte des conflits : lit conflits.json (écrit par python/carte_donnees.py) et l'affiche avec Leaflet.
// Sécurité (fragilité 9) : aucune donnée GDELT n'est insérée comme HTML. Les popups sont construites avec
// textContent, et un lien n'est créé que pour une adresse http(s).
'use strict';

const COULEURS = { confirme: '#1a7f37', corrobore: '#d1242f', non_verifie: '#fb8500' };
const ABSENT = '#6f42c1';

const carte = L.map('carte', { worldCopyJump: true }).setView([20, 0], 2);
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
  attribution: 'Tuiles &copy; Esri &middot; Données : GDELT, ACLED, UCDP', maxZoom: 18
}).addTo(carte);
const couche = L.layerGroup().addTo(carte);
const coucheAbsents = L.layerGroup();

let donnees = { evenements: [] };
let absents = { evenements: [] };

function lienSur(adresse) {
  try {
    const u = new URL(adresse);
    return (u.protocol === 'http:' || u.protocol === 'https:') ? u.href : null;
  } catch (e) {
    return null;
  }
}

function element(balise, texte, classe) {
  const n = document.createElement(balise);
  if (texte !== undefined) n.textContent = texte;
  if (classe) n.className = classe;
  return n;
}

function dateLisible(aaaammjj) {
  const s = String(aaaammjj || '');
  return s.length >= 8 ? `${s.slice(6, 8)}/${s.slice(4, 6)}/${s.slice(0, 4)}` : s;
}

function popup(e) {
  const div = element('div');
  div.appendChild(element('div', e.titre || e.lieu, 'popup-titre'));
  div.appendChild(element('div', `${e.lieu} · ${dateLisible(e.date)} · code ${e.code}`, 'popup-meta'));
  if (e.acteurs) div.appendChild(element('div', e.acteurs));
  const statut = { confirme: 'confirmé', corrobore: 'corroboré', non_verifie: 'non vérifié' }[e.statut] || e.statut;
  div.appendChild(element('div', `Score ${e.score} · ${statut} · ${e.sources_48h} source(s) en 48 h`));
  if (e.relocalise) div.appendChild(element('div', `Déplacé : GDELT le plaçait à ${e.lieu_gdelt}`, 'popup-meta'));
  const lien = lienSur(e.source);
  if (lien) {
    const a = element('a', e.domaine || 'source');
    a.href = lien;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    div.appendChild(a);
  }
  return div;
}

function cochees(nom) {
  return new Set([...document.querySelectorAll(`input[name="${nom}"]:checked`)].map(i => i.value));
}

function afficher() {
  const statuts = cochees('statut');
  const pertinences = cochees('pertinence');
  couche.clearLayers();
  let n = 0;
  for (const e of donnees.evenements) {
    if (!statuts.has(e.statut) || !pertinences.has(e.pertinence)) continue;
    if (!Number.isFinite(e.lat) || !Number.isFinite(e.lon)) continue;
    L.circleMarker([e.lat, e.lon], {
      radius: e.statut === 'non_verifie' ? 5 : 7, color: COULEURS[e.statut] || '#888', weight: 1, fillOpacity: 0.7
    }).bindPopup(() => popup(e)).addTo(couche);
    n += 1;
  }
  coucheAbsents.clearLayers();
  for (const r of absents.evenements) {
    const lat = Number(r.lat), lon = Number(r.lon);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
    const d = element('div');
    d.appendChild(element('div', `${r.acteurs || ''}`, 'popup-titre'));
    d.appendChild(element('div', `${String(r.source).toUpperCase()} · ${r.pays || ''} · ${r.date}`, 'popup-meta'));
    d.appendChild(element('div', 'Absent des articles indexés par GDELT'));
    L.circleMarker([lat, lon], { radius: 5, color: ABSENT, weight: 1, fillOpacity: 0.6 })
      .bindPopup(() => d).addTo(coucheAbsents);
  }
  const maj = donnees.mise_a_jour ? new Date(donnees.mise_a_jour).toLocaleString('fr-FR') : '?';
  document.getElementById('fenetre').textContent = `(${donnees.heures || 24} h)`;
  document.getElementById('info').textContent =
    `${n} évènements affichés sur ${donnees.evenements.length} · mise à jour ${maj}` +
    (donnees.references_disponibles ? '' : ' · ACLED/UCDP non disponibles (statut « confirmé » absent)');
}

async function lireJson(nom) {
  const r = await fetch(`${nom}?t=${Date.now()}`, { cache: 'no-store' });   // évite une ancienne version en cache
  if (!r.ok) throw new Error(`${nom} : ${r.status}`);
  return r.json();
}

function afficherPresse(p) {
  const resume = document.getElementById('presse-resume');
  const liste = document.getElementById('presse-articles');
  liste.replaceChildren();
  if (!p || !p.disponible) {
    resume.textContent = 'Service de presse indisponible' + (p && p.raison ? ` (${p.raison}).` : '.');
    return;
  }
  const sites = (p.domaines || []).slice(0, 3).map(d => `${d[0]} (${d[1]})`).join(', ');
  resume.textContent = `${p.articles}${p.plafonne ? '+' : ''} articles sur des conflits armés` +
    (sites ? ` · surtout ${sites}` : '') + (p.interroge_a ? ` · interrogé à ${new Date(p.interroge_a).toLocaleTimeString('fr-FR')}` : '');
  for (const a of (p.recents || [])) {
    const li = element('li');
    const lien = lienSur(a.url);
    if (lien) {
      const l = element('a', a.titre || a.domaine);
      l.href = lien;
      l.target = '_blank';
      l.rel = 'noopener noreferrer';
      li.appendChild(l);
    } else {
      li.textContent = a.titre || a.domaine;
    }
    liste.appendChild(li);
  }
}

async function charger() {
  lireJson('presse.json').then(afficherPresse).catch(() => afficherPresse(null));
  try {
    donnees = await lireJson('conflits.json');
    absents = await lireJson('absents.json').catch(() => ({ evenements: [] }));
    afficher();
  } catch (err) {
    document.getElementById('info').textContent = `Données indisponibles (${err.message}). Nouvel essai dans une minute.`;
  }
}

document.querySelectorAll('#panneau input[name]').forEach(i => i.addEventListener('change', afficher));
document.getElementById('absents').addEventListener('change', ev => {
  if (ev.target.checked) coucheAbsents.addTo(carte); else carte.removeLayer(coucheAbsents);
});
charger();
setInterval(charger, 60 * 1000);
