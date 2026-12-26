/* Jokkoo — discussion : messages, audio, jeux */
(function () {
  const cfg = window.JOKKOO_CHAT;
  const $ = (id) => document.getElementById(id);
  const { esc } = window.JokkooJeux;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(`${proto}://${location.host}/ws/chat/${cfg.discussionId}/`);
  const messagesEl = $('messages'), typingEl = $('typing'), statusDot = $('statusDot');
  const statusText = $('statusText'), panneau = $('jeuPanel'), input = $('msgInput');

  // Les fenêtres doivent être hors de .jk-wrap (z-index: 1), sinon le voile de
  // Bootstrap passe devant et intercepte les clics.
  const fenetre = (id) => {
    document.body.appendChild($(id));
    return bootstrap.Modal.getOrCreateInstance($(id));
  };
  const invitation = fenetre('jeuInviteModal');
  const depart = fenetre('departModal');

  let jePars = false, discussionFinie = false, typingTimer = null, absence = null;
  const envoyer = (objet) => { if (ws.readyState === 1 && !discussionFinie) ws.send(JSON.stringify(objet)); };
  const cEstMoi = (userId, guestId) => (cfg.monUserId ? userId === cfg.monUserId : !userId && guestId === cfg.monGuest);

  // --- Messages ---
  function bulle(classe, contenu) {
    const div = document.createElement('div');
    div.className = `bubble ${classe}`;
    if (contenu instanceof Node) div.appendChild(contenu); else div.textContent = contenu;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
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

  $('chatForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const contenu = input.value.trim();
    if (!contenu || ws.readyState !== 1) return;
    envoyer({ action: 'message', contenu });
    input.value = '';
  });
  let dernierTyping = 0;
  input.addEventListener('input', () => {
    if (Date.now() - dernierTyping < 800) return;
    dernierTyping = Date.now();
    envoyer({ action: 'typing' });
  });

  // --- Jeux ---
  let partieId = null, enCours = false, cacher = null, invitationOuverte = false;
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
      // La page se recharge après la connexion : on retient le jeu demandé
      window.JokkooCompte.ouvrir({ apres: () => { sessionStorage.setItem('jeuVoulu', `${cfg.discussionId}:${id}`); location.reload(); } });
      return;
    }
    envoyer({ action: 'invite_jeu', jeu_id: Number(id) });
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
      // L'invitation est réaffichée après la connexion, ou si la fenêtre est fermée
      window.JokkooCompte.ouvrir({ annule: () => { if (invitationOuverte && !discussionFinie) invitation.show(); } });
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
    invitationOuverte = vue.statut === 'invitation' && !vue.lanceur;
    const nom = `${vue.jeu.icone} ${vue.jeu.nom}`;
    if (vue.statut === 'invitation') {
      if (vue.lanceur) { ouvrirPanneau(`Invitation envoyée pour ${esc(nom)}. En attente…`, 'Annuler'); return; }
      if (nouvelle) fermerPanneau();
      partieId = vue.id;
      $('jeuInviteTitre').textContent = nom;
      $('jeuInviteTexte').textContent = `Inconnu(e) te propose « ${vue.jeu.nom} ». Entre dans le jeu ?`;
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
        avis('<strong class="jeu-parti">🚪 L’inconnu a quitté le jeu.</strong>', '<button type="button" class="btn btn-jk btn-sm" data-autre-jeu>Choisir un autre jeu</button>');
        bulle('system', 'L’inconnu a quitté le jeu.');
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
          method: 'POST', body: corps, headers: { 'X-CSRFToken': cfg.csrf },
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
    bulle('system', 'Inconnu(e) a quitté la discussion.');
    statusDot.classList.add('offline');
    statusText.textContent = 'Parti(e)';
    typingEl.textContent = '';
    fermerPanneau();
    annulerAudio();
    document.querySelectorAll('[data-audio]').forEach((el) => el.remove());
    input.disabled = true;
    input.placeholder = 'Discussion terminée';
    document.querySelectorAll('.btn-send, .btn-jeux-mini').forEach((b) => { b.disabled = true; });
    $('jeuxBox').classList.remove('show');
    invitation.hide();
    depart.show();
  }
  $('formSuivant').addEventListener('submit', () => { jePars = true; });

  // --- Réception ---
  ws.onmessage = (ev) => {
    const data = JSON.parse(ev.data);
    const moi = cEstMoi(data.auteur_user_id ?? data.user_id, data.auteur_guest || data.guest_id);
    if (data.type === 'message') {
      if (data.type_msg === 'audio') {
        const boite = document.createElement('div');
        boite.dataset.audio = data.id;
        boite.appendChild(lecteur(data.id));
        bulle(moi ? 'me' : 'them', boite);
      } else bulle(moi ? 'me' : 'them', data.contenu);
    } else if (data.type === 'typing' && !moi) {
      typingEl.textContent = 'Inconnu(e) écrit…';
      clearTimeout(typingTimer);
      typingTimer = setTimeout(() => { typingEl.textContent = ''; }, 1500);
    } else if (data.type === 'presence' && !moi && !discussionFinie) {
      statusDot.classList.toggle('offline', data.event !== 'online');
      statusText.textContent = data.event === 'online' ? 'Connecté' : 'Hors ligne';
      // Page fermée en pleine partie (8 s pour laisser passer un simple rechargement)
      clearTimeout(absence);
      if (data.event !== 'online') absence = setTimeout(() => { if (enCours && !discussionFinie) bulle('system', 'L’inconnu n’est plus là. Tu peux quitter le jeu.'); }, 8000);
    } else if (data.type === 'systeme' && data.event === 'quitte') {
      if (!jePars) alerterDepart();
    } else if (data.type === 'jeu') recevoirJeu(data.vue);
    else if (data.type === 'jeu_refus') {
      if (enCours) bulle('system', data.message);
      else if (data.premium) avis(esc(data.message), boutonPremium);
      else passager(esc(data.message));
    }
  };
  ws.onopen = () => {
    const [discussion, id] = (sessionStorage.getItem('jeuVoulu') || '').split(':');
    sessionStorage.removeItem('jeuVoulu');
    if (id && Number(discussion) === cfg.discussionId && cfg.monUserId) inviter(id);
  };
  ws.onclose = () => {
    if (discussionFinie || jePars) return;
    statusDot.classList.add('offline');
    statusText.textContent = 'déconnecté — recharge la page';
  };
})();
