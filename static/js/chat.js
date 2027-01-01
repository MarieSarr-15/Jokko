/* Jokkoo — discussion : messages, audio, jeux */
(function () {
  const cfg = window.JOKKOO_CHAT;
  const $ = (id) => document.getElementById(id);
  const { esc } = window.JokkooJeux;
  const messagesEl = $('messages'), typingEl = $('typing'), statusDot = $('statusDot');
  const statusText = $('statusText'), panneau = $('jeuPanel'), input = $('msgInput');

  // Les fenêtres doivent être hors de .jk-wrap (z-index: 1), sinon le voile de
  // Bootstrap passe devant et intercepte les clics.
  const fenetre = (id) => {
    document.body.appendChild($(id));
    return bootstrap.Modal.getOrCreateInstance($(id));
  };
  const invitation = fenetre('jeuInviteModal');

  let jePars = false, discussionFinie = false, typingTimer = null, absence = null;
  let fil = null, dernierId = Number(cfg.dernierId) || 0;
  const envoyer = (objet) => Boolean(fil && !discussionFinie && fil.envoyer(objet));
  const patienter = () => { if (!discussionFinie) passager('Reconnexion en cours. Réessaie dans un instant.'); };
  const cEstMoi = (userId, guestId) => (cfg.monUserId ? userId === cfg.monUserId : !userId && guestId === cfg.monGuest);

  // --- Messages ---
  function bulle(classe, contenu) {
    const div = document.createElement('div');
    div.className = `bubble ${classe}`;
    if (contenu instanceof Node) div.appendChild(contenu); else div.textContent = contenu;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return div;
  }

  function lecteur(id) {
    const audio = document.createElement('audio');
    audio.controls = true;
    audio.preload = 'metadata';
    audio.src = `/chat/audio/${id}/`;
    return audio;
  }
  document.querySelectorAll('[data-audio]').forEach((el) => el.appendChild(lecteur(el.dataset.audio)));
  messagesEl.scrollTop = messagesEl.scrollHeight;

  const enRoute = new Map(); // messages pas encore confirmés par le serveur
  let pret = false;
  $('chatForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const contenu = input.value.trim();
    if (!contenu || discussionFinie) return;
    // Affiché tout de suite ; s'il y a une coupure, il partira au retour du réseau
    const cle = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    const div = bulle('me', contenu);
    enRoute.set(cle, { contenu, div });
    setTimeout(() => { if (enRoute.has(cle)) div.classList.add('en-route'); }, 1500);
    if (pret) envoyer({ action: 'message', contenu, cle });
    input.value = '';
  });
  let dernierTyping = 0;
  input.addEventListener('input', () => {
    if (Date.now() - dernierTyping < 800) return;
    dernierTyping = Date.now();
    envoyer({ action: 'typing' });
  });

  // --- Cadeaux ---
  function texteCadeau(c, moi) {
    return moi ? `🎁 Tu as envoyé ${c.nom} ${c.emoji}` : `🎁 Tu as reçu un cadeau de ${cfg.nom} : ${c.nom} ${c.emoji}`;
  }
  // Une grande image au centre et une pluie de petites, puis tout disparaît
  function animer(c) {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.querySelectorAll('.cadeau-scene').forEach((s) => s.remove());
    const scene = document.createElement('div');
    scene.className = `cadeau-scene${c.surprise ? ' surprise' : ''}`;
    scene.setAttribute('aria-hidden', 'true');
    scene.innerHTML = `${c.surprise ? '<span class="cadeau-boite">🎁</span>' : ''}<span class="cadeau-grand">${esc(c.emoji)}</span>${
      Array.from({ length: 18 }, () => `<i style="left:${Math.random() * 100}%;animation-delay:${(Math.random() * 1.2 + (c.surprise ? 1.1 : 0)).toFixed(2)}s;font-size:${(1.2 + Math.random() * 1.6).toFixed(1)}rem">${esc(c.emoji)}</i>`).join('')}`;
    document.body.appendChild(scene);
    setTimeout(() => scene.remove(), c.surprise ? 4800 : 3600);
  }
  const boiteCadeaux = () => bootstrap.Collapse.getOrCreateInstance($('cadeauxBox'), { toggle: false });
  document.querySelectorAll('[data-cadeau]').forEach((b) => b.addEventListener('click', () => {
    boiteCadeaux().hide();
    if (!envoyer({ action: 'cadeau', cadeau: b.dataset.cadeau })) patienter();
  }));
  // Un seul tiroir ouvert à la fois
  $('cadeauxBox').addEventListener('show.bs.collapse', () => fermerListe());
  $('jeuxBox').addEventListener('show.bs.collapse', () => boiteCadeaux().hide());

  // --- Jeux ---
  let partieId = null, enCours = false, partieOuverte = false, cacher = null, invitationOuverte = false;
  const jeu = window.JokkooJeux.creer($('jeuZone'), {
    envoyer: (coup) => envoyer({ action: 'coup', partie_id: partieId, coup }),
    actionsFin: (vue) => `<button type="button" class="btn btn-jk btn-sm" data-rejouer="${vue.jeu.id}">Rejouer</button>
      <button type="button" class="btn btn-jk-ghost btn-sm" data-fermer>Fermer</button>`,
  });

  function ouvrirPanneau(texte, quitter) {
    clearTimeout(cacher);
    panneau.classList.remove('d-none');
    $('jeuQuitter').classList.toggle('d-none', !quitter);
    $('jeuQuitter').textContent = quitter || '';
    if (texte !== null) { jeu.vider(); $('jeuZone').innerHTML = `<p class="mb-0">${texte}</p>`; }
  }
  function fermerPanneau() { clearTimeout(cacher); jeu.vider(); panneau.classList.add('d-none'); partieId = null; }
  // Message important : reste affiché jusqu'à ce qu'on le ferme
  function avis(texte, boutons = '') {
    ouvrirPanneau(texte);
    $('jeuZone').insertAdjacentHTML('beforeend', `<div class="jeu-actions">${boutons}<button type="button" class="btn btn-jk-ghost btn-sm" data-fermer>Fermer</button></div>`);
  }
  const boutonPremium = '<a class="btn btn-jk btn-sm" href="/premium/" target="_blank" rel="noopener">S’abonner</a>';
  function passager(texte) { ouvrirPanneau(texte); cacher = setTimeout(fermerPanneau, 4000); }

  const fermerListe = () => bootstrap.Collapse.getOrCreateInstance($('jeuxBox'), { toggle: false }).hide();
  const inviter = (id) => {
    fermerListe();
    if (!cfg.monUserId) {
      // La page se recharge avec le nouveau pseudo : on retient le jeu demandé
      sessionStorage.setItem('jeuVoulu', `${cfg.discussionId}:${id}`);
      window.JokkooCompte.pseudo(() => location.reload());
      return;
    }
    if (!envoyer({ action: 'invite_jeu', jeu_id: Number(id) })) patienter();
  };
  document.querySelectorAll('[data-jeu]').forEach((b) => b.addEventListener('click', () => inviter(b.dataset.jeu)));
  panneau.addEventListener('click', (e) => {
    const rejouer = e.target.closest('[data-rejouer]');
    if (rejouer) inviter(rejouer.dataset.rejouer);
    if (e.target.closest('[data-autre-jeu]')) { fermerPanneau(); bootstrap.Collapse.getOrCreateInstance($('jeuxBox'), { toggle: false }).show(); }
    else if (e.target.closest('[data-fermer]')) fermerPanneau();
  });
  $('jeuQuitter').addEventListener('click', () => envoyer({ action: 'quitter_jeu', partie_id: partieId }));
  const repondre = (accepter) => {
    invitation.hide();
    fermerListe();
    if (accepter && !cfg.monUserId) {
      // La page se recharge avec le nouveau pseudo : on entre alors tout de suite dans ce jeu
      sessionStorage.setItem('jeuAccepte', partieId);
      window.JokkooCompte.pseudo(() => location.reload());
      return;
    }
    envoyer({ action: 'repondre_jeu', partie_id: partieId, accepter });
  };
  $('jeuAccepter').addEventListener('click', () => repondre(true));
  $('jeuRefuser').addEventListener('click', () => repondre(false));

  function recevoirJeu(vue) {
    if (discussionFinie) return;
    // Une vieille partie ne doit pas remplacer la plus récente
    if (partieId && vue.id < partieId) return;
    const nouvelle = vue.id !== partieId;
    partieId = vue.id;
    enCours = vue.statut === 'en_cours';
    partieOuverte = enCours || vue.statut === 'invitation';
    invitationOuverte = vue.statut === 'invitation' && !vue.lanceur;
    const nom = `${vue.jeu.icone} ${vue.jeu.nom}`;
    if (vue.statut === 'invitation') {
      if (vue.lanceur) { ouvrirPanneau(`Invitation envoyée pour ${esc(nom)}. En attente…`, 'Annuler'); return; }
      if (nouvelle) fermerPanneau();
      partieId = vue.id;
      const accepte = Number(sessionStorage.getItem('jeuAccepte')) === vue.id;
      sessionStorage.removeItem('jeuAccepte');
      if (accepte && cfg.monUserId) { envoyer({ action: 'repondre_jeu', partie_id: vue.id, accepter: true }); return; }
      $('jeuInviteTitre').textContent = nom;
      $('jeuInviteTexte').textContent = `${cfg.nom} te propose « ${vue.jeu.nom} ». Entre dans le jeu ?`;
      invitation.show();
      return;
    }
    invitation.hide();
    if (vue.statut === 'refusee') {
      if (vue.epuise) avis(esc(vue.message), vue.epuise === 'moi' ? boutonPremium : '');
      else if (vue.lanceur) passager('Invitation refusée ou annulée.'); else fermerPanneau();
    } else if (vue.abandon) {
      if (vue.jai_quitte) passager('Tu as quitté le jeu.');
      else {
        avis(`<strong class="jeu-parti">🚪 ${esc(cfg.nom)} a quitté le jeu.</strong>`, '<button type="button" class="btn btn-jk btn-sm" data-autre-jeu>Choisir un autre jeu</button>');
        bulle('system', `${cfg.nom} a quitté le jeu.`);
      }
    }
    else {
      ouvrirPanneau(null, vue.statut === 'en_cours' ? 'Quitter le jeu' : '');
      jeu.afficher(vue);
    }
  }

  // --- Message audio ---
  const DUREE_MAX = 60;
  let enregistreur = null, morceaux = [], chrono = null, audioPret = null;
  const micro = $('btnMicro'), zoneAudio = $('audioZone');

  function zone(html) { zoneAudio.innerHTML = html; zoneAudio.classList.toggle('d-none', !html); }
  function annulerAudio() {
    clearInterval(chrono);
    if (enregistreur && enregistreur.state !== 'inactive') { enregistreur.onstop = null; enregistreur.stop(); }
    enregistreur?.stream.getTracks().forEach((t) => t.stop());
    enregistreur = null; audioPret = null;
    const ecoute = zoneAudio.querySelector('audio');
    if (ecoute) URL.revokeObjectURL(ecoute.src);
    zone('');
    micro.disabled = discussionFinie;
  }
  function erreurAudio(texte) {
    annulerAudio();
    zone(`<span role="alert">${esc(texte)}</span><button type="button" class="btn btn-jk-ghost btn-sm" data-audio-non>Fermer</button>`);
  }

  micro.addEventListener('click', async () => {
    if (!navigator.mediaDevices || !window.MediaRecorder) {
      erreurAudio('Le micro n’est pas disponible ici (il faut un site sécurisé en https).');
      return;
    }
    micro.disabled = true;
    let flux;
    try { flux = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { erreurAudio('Autorise le micro dans ton navigateur pour envoyer un audio.'); return; }
    if (discussionFinie) { flux.getTracks().forEach((t) => t.stop()); return; }
    morceaux = [];
    enregistreur = new MediaRecorder(flux, { audioBitsPerSecond: 48000 });
    enregistreur.ondataavailable = (e) => morceaux.push(e.data);
    enregistreur.onstop = () => {
      clearInterval(chrono);
      flux.getTracks().forEach((t) => t.stop());
      audioPret = new Blob(morceaux, { type: enregistreur.mimeType });
      zone(`<audio controls src="${URL.createObjectURL(audioPret)}"></audio>
        <button type="button" class="btn btn-jk-ghost btn-sm" data-audio-non>Supprimer</button>
        <button type="button" class="btn btn-jk btn-sm" data-audio-oui>Envoyer</button>`);
    };
    enregistreur.start();
    const debut = Date.now();
    zone(`<span class="audio-point"></span><span id="audioTemps">0:00 / 1:00</span>
      <button type="button" class="btn btn-jk-ghost btn-sm" data-audio-non>Annuler</button>
      <button type="button" class="btn btn-jk btn-sm" data-audio-stop>Arrêter</button>`);
    chrono = setInterval(() => {
      const s = Math.floor((Date.now() - debut) / 1000);
      $('audioTemps').textContent = `0:${String(Math.min(s, 59)).padStart(2, '0')} / 1:00`;
      if (s >= DUREE_MAX && enregistreur.state === 'recording') enregistreur.stop();
    }, 250);
  });

  zoneAudio.addEventListener('click', async (e) => {
    if (e.target.closest('[data-audio-non]')) annulerAudio();
    else if (e.target.closest('[data-audio-stop]')) enregistreur.stop();
    else if (e.target.closest('[data-audio-oui]') && audioPret) {
      e.target.disabled = true;
      const corps = new FormData();
      corps.append('audio', audioPret, 'audio');
      try {
        const r = await fetch(`/chat/${cfg.discussionId}/audio/`, {
          method: 'POST', body: corps, headers: { 'X-CSRFToken': window.JokkooCompte.csrf() || cfg.csrf },
        });
        if (r.ok) annulerAudio();
        else erreurAudio((await r.json().catch(() => ({}))).erreur || 'L’audio n’a pas pu être envoyé.');
      } catch { erreurAudio('Connexion perdue : l’audio n’a pas été envoyé.'); }
    }
  });

  // --- Fin de la discussion ---
  function alerterDepart() {
    if (discussionFinie) return;
    discussionFinie = true;
    clearTimeout(absence);
    fil.arreter();
    bulle('system', cfg.ami ? 'Cette discussion est terminée.' : 'Inconnu a quitté la discussion.');
    statusDot.classList.add('offline');
    statusText.textContent = 'Parti(e)';
    typingEl.textContent = '';
    fermerPanneau();
    annulerAudio();
    document.querySelectorAll('[data-audio]').forEach((el) => el.remove());
    input.disabled = true;
    input.placeholder = 'Discussion terminée';
    document.querySelectorAll('.btn-send:not([data-signaler]), .btn-jeux-mini').forEach((b) => { b.disabled = true; });
    $('jeuxBox').classList.remove('show');
    $('cadeauxBox').classList.remove('show');
    invitation.hide();
    // Rien ne change tout seul : la personne relit la discussion et choisit
    messagesEl.appendChild($('departChoix'));
    $('departChoix').classList.remove('d-none');
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }
  $('formSuivant').addEventListener('submit', () => { jePars = true; fil.arreter(); });

  // --- Amis ---
  let autreLa = false;
  function montrerStatut(ok) {
    const la = ok && (!cfg.ami || autreLa);
    statusDot.classList.toggle('offline', !la);
    statusText.textContent = !ok ? 'Reconnexion…' : !cfg.ami ? 'Connecté' : la ? 'En ligne' : 'Hors ligne';
  }
  // Un message est lu seulement si la page est vraiment devant les yeux
  function direSiJeRegarde() { if (cfg.ami) envoyer({ action: 'regarde', oui: !document.hidden }); }
  document.addEventListener('visibilitychange', direSiJeRegarde);

  const barre = $('amiBarre');
  let demandeEnCours = false; // recharger avant la réponse ferait perdre le pseudo tout neuf
  function montrerAmi(vue, avisAmi = '') {
    if (!barre) return;
    const b = (action, texte, classe = 'btn-jk') => `<button type="button" class="btn ${classe} btn-sm" data-ami="${action}">${texte}</button>`;
    barre.innerHTML = {
      rien: b('demander', '➕ Ajouter en ami'),
      envoyee: '<span>Demande d’ami envoyée. On attend sa réponse.</span>',
      recue: `<span><strong>${esc(vue.pseudo || '')}</strong> veut t’ajouter en ami</span>${b('accepter', 'Accepter')}${b('refuser', 'Refuser', 'btn-jk-ghost')}`,
      amis: '<span>🎉 Vous êtes amis !</span>',
    }[vue.etat] + avisAmi;
  }
  if (barre) {
    montrerAmi(barre.dataset);
    barre.addEventListener('click', async (e) => {
      const bouton = e.target.closest('[data-ami]');
      if (!bouton) return;
      barre.querySelectorAll('button').forEach((x) => { x.disabled = true; });
      demandeEnCours = true;
      try {
        const r = await fetch(`/amis/${cfg.discussionId}/${bouton.dataset.ami}/`, {
          method: 'POST', headers: { 'X-CSRFToken': window.JokkooCompte.csrf() || cfg.csrf, 'X-Requested-With': 'fetch' },
        });
        const data = await r.json();
        if (data.adresse) { location.href = data.adresse; return; }
        if (r.ok) {
          montrerAmi(data);
          if (!cfg.monUserId && !discussionFinie && bouton.dataset.ami !== 'refuser') { location.reload(); return; }
          demandeEnCours = false;
          return;
        }
        montrerAmi({ etat: 'rien' }, `<span class="ami-avis" role="alert">${esc(data.erreur)} ${data.premium ? boutonPremium : ''}</span>`);
      } catch {
        barre.querySelectorAll('button').forEach((x) => { x.disabled = false; });
        bulle('system', 'Ça n’a pas marché. Vérifie ta connexion et réessaie.');
      }
      demandeEnCours = false;
    });
  }

  // --- Réception ---
  // Tout est rattrapé : on envoie ce qui a été écrit pendant la coupure
  function toutEstPret() {
    pret = true;
    direSiJeRegarde();
    enRoute.forEach(({ contenu }, cle) => envoyer({ action: 'message', contenu, cle }));
    const [discussion, id] = (sessionStorage.getItem('jeuVoulu') || '').split(':');
    sessionStorage.removeItem('jeuVoulu');
    if (id && Number(discussion) === cfg.discussionId && cfg.monUserId) inviter(id);
  }

  function recevoir(data) {
    const moi = cEstMoi(data.auteur_user_id ?? data.user_id, data.auteur_guest || data.guest_id);
    if (data.type === 'pret') toutEstPret();
    else if (data.type === 'recharger') { if (!demandeEnCours) setTimeout(() => location.reload(), 800); } // un pseudo vient d'être donné à ce téléphone
    else if (data.type === 'message') {
      const mien = moi && enRoute.get(data.cle);
      if (mien) { mien.div.classList.remove('en-route'); enRoute.delete(data.cle); }
      if (vus.has(data.id)) return;
      vus.add(data.id);
      dernierId = Math.max(dernierId, data.id);
      if (mien) return; // déjà affiché quand il a été écrit
      if (data.type_msg === 'audio') {
        const boite = document.createElement('div');
        boite.dataset.audio = data.id;
        boite.appendChild(lecteur(data.id));
        bulle(moi ? 'me' : 'them', boite);
      } else if (data.type_msg === 'cadeau') {
        bulle('don', texteCadeau(data.cadeau, moi));
        animer(data.cadeau);
      } else bulle(moi ? 'me' : 'them', data.contenu);
    } else if (data.type === 'typing' && !moi) {
      typingEl.textContent = `${cfg.nom} écrit…`;
      clearTimeout(typingTimer);
      typingTimer = setTimeout(() => { typingEl.textContent = ''; }, 1500);
    } else if (data.type === 'presence' && !moi && !discussionFinie) {
      // L'inconnu reste « Connecté » tant qu'il n'a pas quitté. En pleine partie seulement,
      // on prévient après une minute, pour ne pas bloquer l'autre joueur.
      clearTimeout(absence);
      if (cfg.ami) { autreLa = data.event === 'online'; montrerStatut(true); }
      if (data.event !== 'online') {
        absence = setTimeout(() => {
          if (enCours && !discussionFinie) bulle('system', `${cfg.nom} met du temps à jouer. Tu peux l’attendre ou quitter le jeu.`);
        }, 60000);
      }
    } else if (data.type === 'systeme' && data.event === 'quitte') {
      if (!jePars) alerterDepart();
    } else if (data.type === 'jeu') recevoirJeu(data.vue);
    else if (data.type === 'ami') { if (data.etat === 'amis' && !cfg.ami) location.reload(); else montrerAmi(data); }
    else if (data.type === 'cadeau_refus') avis(`🔒 ${esc(data.message)}`, boutonPremium);
    else if (data.type === 'jeu_refus') {
      if (enCours) bulle('system', data.message);
      else if (data.premium) avis(esc(data.message), boutonPremium);
      else passager(esc(data.message));
    }
  }

  const vus = new Set();
  fil = window.JokkooFil({
    adresse: () => { pret = false; return `/ws/chat/${cfg.discussionId}/?depuis=${dernierId}${partieOuverte ? `&partie=${partieId}` : ''}`; },
    recevoir,
    statut: (ok) => {
      if (discussionFinie) return;
      montrerStatut(ok);
    },
  });
})();
