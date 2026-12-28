/* Jokkoo — salon de discussion à plusieurs */
(function () {
  const cfg = window.JOKKOO_SALON;
  const $ = (id) => document.getElementById(id);
  const liste = $('salonMessages'), input = $('salonInput'), avisEl = $('salonAvis'), monde = $('salonMonde');
  let fil = null, enAttente = null, ensuite = null;

  // Quitter le salon efface la discussion sur ce téléphone : au retour, on ne voit que les nouveaux messages.
  // Actualiser la page n'est pas quitter.
  const QUITTE = `salonQuitte-${cfg.code}`, DEBUT = `salonDebut-${cfg.code}`;
  const lire = (memoire, cle) => { try { return Number(window[memoire].getItem(cle)) || 0; } catch { return 0; } };
  const garder = (memoire, cle, v) => { try { window[memoire].setItem(cle, v); } catch { /* stockage bloqué */ } };
  const actualisee = performance.getEntriesByType('navigation')[0]?.type === 'reload';
  let debut = actualisee ? lire('sessionStorage', DEBUT) : lire('localStorage', QUITTE), dernier = debut;
  garder('sessionStorage', DEBUT, debut);
  window.addEventListener('pagehide', () => garder('localStorage', QUITTE, dernier));
  window.addEventListener('pageshow', (e) => {
    if (!e.persisted) return;   // page gardée en mémoire par le bouton retour
    debut = dernier;
    garder('sessionStorage', DEBUT, debut);
    liste.replaceChildren();
  });

  function el(balise, classe, texte) {
    const e = document.createElement(balise);
    if (classe) e.className = classe;
    if (texte !== undefined) e.textContent = texte;
    return e;
  }

  function ajouter(m) {
    if (m.id <= debut) return;
    dernier = Math.max(dernier, m.id);
    if (liste.querySelector(`[data-id="${m.id}"]`)) return; // déjà là après une reconnexion
    // On ne fait pas descendre quelqu'un qui relit plus haut
    const enBas = liste.scrollHeight - liste.scrollTop - liste.clientHeight < 120;
    const bulle = el('div', `bubble ${m.moi ? 'me' : 'them'}`);
    bulle.dataset.id = m.id;
    const tete = el('div', 'salon-tete');
    tete.appendChild(el('strong', '', m.moi ? `Toi · Inconnu ${m.numero}` : `Inconnu ${m.numero}`));
    tete.appendChild(el('small', '', m.heure));
    if (!m.moi) {
      const b = el('button', 'salon-signaler', '🚩');
      b.type = 'button';
      b.dataset.signaler = m.id;
      b.title = 'Signaler ce message';
      b.setAttribute('aria-label', `Signaler le message de Inconnu ${m.numero}`);
      tete.appendChild(b);
    }
    bulle.append(tete, el('div', '', m.contenu));
    liste.querySelector('.salon-vide')?.remove();
    liste.appendChild(bulle);
    if (enBas || m.moi) liste.scrollTop = liste.scrollHeight;
  }

  function avis(texte, lien) {
    avisEl.replaceChildren(el('span', '', texte));
    if (lien === 'premium') {
      const a = el('a', 'btn btn-jk btn-sm', 'S’abonner');
      a.href = '/premium/';
      avisEl.appendChild(a);
    }
    avisEl.classList.toggle('d-none', !texte);
  }

  function compteur(n) {
    if (n === null) avis('');
    else if (n === 0) avis('Tu as écrit tous tes messages du jour. Reviens demain, ou abonne-toi pour écrire sans limite.', 'premium');
    else avis(`Il te reste ${n} message${n > 1 ? 's' : ''} aujourd’hui.`);
  }

  // Premier message : le téléphone reçoit son pseudo, puis on rouvre le fil et on reprend l'action
  function avecPseudo(action) {
    window.JokkooCompte.pseudo(() => {
      cfg.connecte = true;
      ensuite = action;
      fil.arreter();
      ouvrirFil();
    });
  }

  const RECEVOIR = {
    historique(d) {
      // Parti juste avant une coupure : on ne le laisse pas dans la case
      if (enAttente && d.messages.some((m) => m.moi && m.contenu === enAttente && !liste.querySelector(`[data-id="${m.id}"]`))) input.value = '';
      enAttente = null;
      d.messages.forEach(ajouter);
      if (!liste.querySelector('.bubble')) liste.appendChild(el('div', 'bubble system salon-vide', debut ? 'Pas de nouveau message. Lance la discussion !' : 'C’est calme ici. Lance la discussion !'));
      compteur(d.restants);
      if (ensuite) { const action = ensuite; ensuite = null; action(); }
    },
    message(d) { ajouter(d.message); },
    restants(d) {
      // Le message est bien parti : on vide la case, sauf si la suite est déjà en train d'être écrite
      if (input.value.trim() === enAttente) input.value = '';
      enAttente = null;
      compteur(d.restants);
    },
    compte(d) { monde.textContent = `${d.nombre} personne${d.nombre > 1 ? 's' : ''} en ce moment`; },
    efface(d) { liste.querySelector(`[data-id="${d.id}"]`)?.remove(); },
    info(d) { avis(d.message); },
    refus(d) { enAttente = null; avis(d.message, d.premium ? 'premium' : ''); },
  };

  function ecrire() {
    const contenu = input.value.trim();
    if (!contenu || enAttente) return;
    if (!cfg.connecte) { avecPseudo(ecrire); return; }
    if (!fil.envoyer({ action: 'message', contenu })) { avis('Reconnexion en cours. Réessaie dans un instant.'); return; }
    enAttente = contenu;
  }
  $('salonForm').addEventListener('submit', (e) => { e.preventDefault(); ecrire(); });

  liste.addEventListener('click', (e) => {
    const b = e.target.closest('[data-signaler]');
    if (!b) return;
    if (!window.confirm('Signaler ce message ?')) return;
    const signaler = () => { b.disabled = fil.envoyer({ action: 'signaler', id: Number(b.dataset.signaler) }); };
    if (cfg.connecte) signaler(); else avecPseudo(signaler);
  });

  function ouvrirFil() {
    fil = window.JokkooFil({
      adresse: () => `/ws/salon/${cfg.code}/`,
      recevoir: (d) => RECEVOIR[d.type]?.(d),
      statut: (ok) => { if (!ok) monde.textContent = 'Reconnexion…'; },
    });
  }
  ouvrirFil();
})();
