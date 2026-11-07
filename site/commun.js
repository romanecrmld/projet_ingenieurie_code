// Code commun aux deux pages (carte et tableau de bord) : lecture des données, formats, outils d'affichage sûrs.
// Sécurité : aucune donnée venue de GDELT ou de l'API n'est insérée comme HTML. Tout passe par textContent, et un lien
// n'est créé que pour une adresse http(s). Le style passe par des classes CSS (la politique de sécurité interdit les
// styles en ligne) ; seules les largeurs de barres sont réglées par la propriété `style.width` du DOM, qui est permise.
'use strict';

(function () {
  const STATUTS = {
    corrobore: { libelle: 'Corroboré', classe: 's-corrobore', description: '3 sites différents en 48 h' },
    confirme: { libelle: 'Confirmé', classe: 's-confirme', description: 'retrouvé dans ACLED ou UCDP' },
    non_verifie: { libelle: 'Non vérifié', classe: 's-non-verifie', description: 'une seule source pour l\'instant' },
  };
  const PERTINENCES = {
    pertinent: { libelle: 'Pertinent', description: 'score de 60 ou plus' },
    a_verifier: { libelle: 'À vérifier', description: 'score de 50 à 59' },
  };

  // Thème clair / sombre : le choix de l'utilisateur est mémorisé ; sans choix, on suit le système
  const CLE_THEME = 'theme-conflits';
  const systemeSombre = window.matchMedia('(prefers-color-scheme: dark)');
  function themeActuel() {
    return document.documentElement.dataset.theme || (systemeSombre.matches ? 'dark' : 'light');
  }
  function appliquerTheme(t, memoriser) {
    document.documentElement.dataset.theme = t;
    if (memoriser) { try { localStorage.setItem(CLE_THEME, t); } catch (e) { /* stockage refusé : tant pis */ } }
    document.dispatchEvent(new Event('themechange'));
  }
  (function initialiserTheme() {
    let choisi = new URLSearchParams(window.location.search).get('theme');
    if (choisi !== 'light' && choisi !== 'dark') { try { choisi = localStorage.getItem(CLE_THEME); } catch (e) { choisi = null; } }
    if (choisi === 'light' || choisi === 'dark') document.documentElement.dataset.theme = choisi;
  })();

  function element(balise, texte, classe) {
    const n = document.createElement(balise);
    if (texte !== undefined && texte !== null) n.textContent = texte;
    if (classe) n.className = classe;
    return n;
  }

  function lienSur(adresse) {
    try {
      const u = new URL(adresse);
      return (u.protocol === 'http:' || u.protocol === 'https:') ? u.href : null;
    } catch (e) {
      return null;
    }
  }

  function lien(texte, adresse) {
    const href = lienSur(adresse);
    if (!href) return element('span', texte);
    const a = element('a', texte);
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    return a;
  }

  async function lireJson(nom) {
    const r = await fetch(`${nom}?t=${Date.now()}`, { cache: 'no-store' });   // jamais une ancienne version en cache
    if (!r.ok) throw new Error(`${nom} : ${r.status}`);
    return r.json();
  }

  // Les titres tirés des adresses sont en minuscules : on met la première lettre en capitale
  const capitaliser = t => { const s = String(t || ''); return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; };

  const nombre = new Intl.NumberFormat('fr-FR');
  const formater = n => nombre.format(n);
  const pourcent = (a, b) => (b ? Math.round((100 * a) / b) : 0);

  function dateLisible(aaaammjj) {
    const s = String(aaaammjj || '');
    return s.length >= 8 ? `${s.slice(6, 8)}/${s.slice(4, 6)}/${s.slice(0, 4)}` : s;
  }

  // Heure de détection (AAAAMMJJHHMMSS, UTC) -> objet Date
  function heureDetection(e) {
    const s = String(e.detection || '');
    if (s.length < 14) return null;
    const d = new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8), +s.slice(8, 10), +s.slice(10, 12), +s.slice(12, 14)));
    return Number.isNaN(d.getTime()) ? null : d;
  }

  function heureLocale(iso) {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? '?' : d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  }

  // Couleur d'une variable CSS (utile à Leaflet, qui a besoin d'une valeur et non d'une variable)
  function couleur(variable) {
    return getComputedStyle(document.documentElement).getPropertyValue(variable).trim();
  }

  function pastilleStatut(statut) {
    const s = STATUTS[statut] || STATUTS.non_verifie;
    return element('span', s.libelle, `pastille-statut ${s.classe}`);
  }

  // En-tête commun : marque, onglets, dernière mise à jour
  function entete(pageCourante) {
    const h = document.getElementById('entete');
    if (!h) return;
    h.replaceChildren();
    const marque = element('a', null, 'marque');
    marque.href = 'index.html';
    marque.appendChild(element('span', null, 'pastille'));
    marque.appendChild(element('span', 'Carte des conflits'));
    h.appendChild(marque);
    const nav = element('nav', null, 'onglets');
    nav.setAttribute('aria-label', 'Pages');
    for (const [page, texte, href] of [['carte', 'Carte', 'index.html'], ['tableau', 'Tableau de bord', 'dashboard.html']]) {
      const a = element('a', texte);
      a.href = href;
      if (page === pageCourante) a.setAttribute('aria-current', 'page');
      nav.appendChild(a);
    }
    h.appendChild(nav);
    const maj = element('span', '', 'maj');
    maj.id = 'maj';
    h.appendChild(maj);
    const bouton = element('button', null, 'theme');
    bouton.type = 'button';
    const miseAJour = () => {
      const sombre = themeActuel() === 'dark';
      bouton.textContent = sombre ? '☀' : '☾';
      bouton.setAttribute('aria-label', sombre ? 'Passer au thème clair' : 'Passer au thème sombre');
      bouton.title = bouton.getAttribute('aria-label');
    };
    bouton.addEventListener('click', () => appliquerTheme(themeActuel() === 'dark' ? 'light' : 'dark', true));
    document.addEventListener('themechange', miseAJour);
    systemeSombre.addEventListener('change', miseAJour);
    miseAJour();
    h.appendChild(bouton);
  }

  function afficherMaj(donnees) {
    const n = document.getElementById('maj');
    if (!n) return;
    n.textContent = donnees && donnees.mise_a_jour ? `Mis à jour à ${heureLocale(donnees.mise_a_jour)}` : '';
  }

  // Panneau « Dans la presse » (réponse de l'API GDELT) : version courte, réutilisée sur la carte
  function presseCourte(p, resume, liste, maxArticles) {
    liste.replaceChildren();
    if (!p || !p.disponible) {
      resume.textContent = 'Service de presse indisponible' + (p && p.raison ? ` (${p.raison}).` : '.');
      return;
    }
    const sites = (p.domaines || []).slice(0, 3).map(d => `${d[0]} (${d[1]})`).join(', ');
    resume.textContent = `${p.articles}${p.plafonne ? '+' : ''} articles sur des conflits armés` + (sites ? ` · surtout ${sites}` : '');
    for (const a of (p.recents || []).slice(0, maxArticles || 5)) {
      const li = element('li');
      li.appendChild(lien(a.titre || a.domaine, a.url));
      liste.appendChild(li);
    }
  }

  window.Conflits = { STATUTS, PERTINENCES, element, lienSur, lien, lireJson, formater, pourcent, dateLisible, capitaliser,
                      heureDetection, heureLocale, couleur, pastilleStatut, entete, afficherMaj, presseCourte,
                      themeActuel, appliquerTheme };
})();
