/* Jokkoo — affichage des jeux (à deux et seul). Le serveur reste seul juge des coups. */
window.JokkooJeux = (function () {
  const sons = window.JokkooSons;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const bouton = (texte, coup, classe = 'btn btn-jk btn-sm') =>
    `<button type="button" class="${classe}" data-coup="${esc(JSON.stringify(coup))}">${esc(texte)}</button>`;
  const attente = (t) => `<p class="jeu-info">${esc(t)}</p>`;

  function creer(el, options) {
    const { envoyer, actionsFin = () => '' } = options;
    let signature = null;
    let precedent = null; // dernière étape affichée, pour ne jouer chaque son qu'une fois
    let minuteurs = [];

    function arreter() {
      minuteurs.forEach(clearInterval);
      minuteurs = [];
    }

    const etatSon = () => (sons.estActif() ? ['🔊', 'Couper le son'] : ['🔇', 'Remettre le son']);
    el.addEventListener('click', (e) => {
      const s = e.target.closest('[data-son]');
      if (s) {
        sons.basculer();
        const [image, nom] = etatSon();
        s.textContent = image;
        s.setAttribute('aria-label', nom);
        s.title = nom;
        return;
      }
      const b = e.target.closest('[data-coup]');
      if (b && !b.disabled && (!b.dataset.confirme || window.confirm(b.dataset.confirme))) envoyer(JSON.parse(b.dataset.coup));
    });
    el.addEventListener('submit', (e) => {
      if (!e.target.matches('.jeu-ecrire')) return;
      e.preventDefault();
      const texte = new FormData(e.target).get('texte').trim();
      if (texte) envoyer({ type: 'ecrire', texte });
    });

    function question(v) {
      const correction = v.phase === 'correction';
      const choix = v.options.map((o, i) => {
        let classe = 'jeu-option', marque = '';
        if (correction && v.bonne !== null) {
          if (i === v.bonne) { classe += ' juste'; marque = ' ✓'; }
          else if (i === v.ma_reponse) { classe += ' faux'; marque = ' ✗'; }
        } else if (i === v.ma_reponse) classe += ' selected';
        if (correction && !v.solo) {
          const qui = [i === v.ma_reponse && 'Toi', i === v.autre_reponse && 'Inconnu(e)'].filter(Boolean);
          if (qui.length) marque += ` <small>${qui.join(' + ')}</small>`;
        }
        const bloque = correction || v.jai_repondu ? 'disabled' : '';
        const coup = esc(JSON.stringify({ type: 'repondre', index: v.index, choix: i }));
        return `<button type="button" class="${classe}" ${bloque} data-coup="${coup}">${esc(o)}${marque}</button>`;
      }).join('');
      let bas = '';
      if (correction) {
        if (v.bonne !== null) {
          const ok = v.ma_reponse === v.bonne;
          const titre = ok ? 'Bien joué !' : v.ma_reponse === null ? 'Temps écoulé !' : 'Raté !';
          bas = `<p class="jeu-info"><strong>${titre}</strong> ${esc(v.explication)}</p>`;
        } else {
          bas = attente(v.ma_reponse === v.autre_reponse ? 'Vous avez choisi pareil ! 🎉' : 'Deux avis différents 😄');
        }
        if (v.solo) bas += bouton(v.index + 1 < v.total ? 'Question suivante' : 'Voir mon résultat', { type: 'suite', index: v.index });
      } else if (v.jai_repondu) bas = attente('Réponse envoyée, on attend l’autre…');
      else if (v.autre_a_repondu) bas = attente('L’autre a déjà répondu !');
      const chrono = v.duree && !correction ? '<div class="jeu-chrono"><span></span></div>' : '';
      return `${chrono}<p class="jeu-question">${esc(v.texte)}</p><div class="jeu-options">${choix}</div>${bas}`;
    }

    function lancerMinuteurs(v) {
      if (v.phase === 'question' && v.duree) {
        const fin = Date.now() + v.restant * 1000;
        const barre = el.querySelector('.jeu-chrono span');
        const maj = () => {
          const reste = Math.max(0, fin - Date.now());
          barre.style.width = `${(reste / (v.duree * 1000)) * 100}%`;
          barre.classList.toggle('urgent', reste < v.duree * 300);
        };
        maj();
        minuteurs.push(setInterval(maj, 100));
        // Répété tant que le serveur n'a pas répondu (réseau instable)
        let prochain = fin + 300;
        minuteurs.push(setInterval(() => {
          if (Date.now() < prochain) return;
          prochain = Date.now() + 1500;
          envoyer({ type: 'temps', index: v.index });
        }, 200));
      }
      if (v.phase === 'correction' && !v.solo) {
        let prochain = Date.now() + v.pause * 1000;
        minuteurs.push(setInterval(() => {
          if (Date.now() < prochain) return;
          prochain = Date.now() + 1500;
          envoyer({ type: 'suite', index: v.index });
        }, 200));
      }
    }

    function morpion(v) {
      const fini = v.phase === 'fini', vu = fini ? null : v.dernier;
      const cases = v.grille.map((c, i) => {
        const apercu = vu && vu.case === i && !c;
        const etat = c || (apercu ? vu.signe : 'fermee');
        const signe = { moi: '✕', autre: '✕', rate: '✕', o: '◯' }[etat] || '';
        const nom = { moi: '✕ trouvé par toi', autre: '✕ trouvé par l’autre', rate: '✕ jamais trouvé', o: '◯', vide: 'vide' }[etat] || 'fermée';
        return `<button type="button" class="morpion-case ${etat}${apercu ? ' apercu' : ''}" ${c || !v.mon_tour ? 'disabled' : ''}
          aria-label="Case ${i + 1}, ${nom}" data-coup="${esc(JSON.stringify({ case: i }))}">${signe}</button>`;
      }).join('');
      if (fini) return `<div class="morpion">${cases}</div>`;
      let info = v.mon_tour ? 'À toi de jouer !' : 'Au tour de l’autre, retiens bien ce qu’il ouvre.';
      if (vu && vu.signe === 'x') info = vu.moi ? 'Bravo, un ✕ ! Rejoue.' : 'L’autre a trouvé un ✕, il rejoue.';
      else if (vu && vu.signe === 'temps') info = vu.moi ? 'Trop lent ! Au tour de l’autre.' : 'L’autre a été trop lent. À toi !';
      else if (vu) info = vu.moi ? 'Raté ! Au tour de l’autre.' : 'Raté pour l’autre. À toi !';
      return `<p class="jeu-question">Cherche la case qui contient <span class="croix">✕</span></p>
        <div class="jeu-chrono"><span></span></div><p class="jeu-info" aria-live="polite">${info}</p><div class="morpion">${cases}</div>`;
    }

    function minuteursMorpion(v) {
      const finTour = Date.now() + v.restant * 1000, finPartie = Date.now() + v.restant_partie * 1000;
      const barre = el.querySelector('.jeu-chrono span'), temps = el.querySelector('#morpionTemps');
      let prochain = Math.min(finTour, finPartie) + 300;
      const maj = () => {
        const reste = Math.max(0, finTour - Date.now()), total = Math.max(0, Math.ceil((finPartie - Date.now()) / 1000));
        barre.style.width = `${(reste / (v.duree_tour * 1000)) * 100}%`;
        barre.classList.toggle('urgent', reste < 1000);
        temps.textContent = `⏱ ${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
        // Répété tant que le serveur n'a pas répondu (réseau instable)
        if (Date.now() >= prochain) { prochain = Date.now() + 1500; envoyer({ type: 'temps', numero: v.numero }); }
      };
      maj();
      minuteurs.push(setInterval(maj, 100));
    }

    // --- Annonce avant chaque jeu ---
    function annonce(v) {
      const info = v.pret ? 'C’est bon ! Le jeu commence dès que l’inconnu a cliqué aussi…' : v.autre_pret ? 'L’inconnu est prêt ✅ Il n’attend que toi !' : '';
      return `<p class="jeu-question text-center">📢 Comment on joue ?</p>
        <ol class="jeu-regles">${v.regles.map((r) => `<li>${esc(r)}</li>`).join('')}</ol>
        <div class="jeu-actions">${v.pret ? '' : bouton(v.solo ? 'J’ai compris' : 'J’ai compris, on joue !', { type: 'pret' }, 'btn btn-jk')}</div>
        ${info ? `<p class="jeu-info text-center" aria-live="polite">${info}</p>` : ''}`;
    }

    // Barre de temps, puis coup envoyé quand elle est vide
    function decompte(v, coup, urgent = 0, texte = null) {
      const fin = Date.now() + v.restant * 1000, barre = el.querySelector('.jeu-chrono span');
      let prochain = fin + 200;
      const maj = () => {
        const reste = Math.max(0, fin - Date.now());
        if (barre) {
          barre.style.width = `${(reste / (v.duree * 1000)) * 100}%`;
          barre.classList.toggle('urgent', reste < urgent);
        }
        if (texte) {
          const s = Math.ceil(reste / 1000);
          texte.textContent = `⏱ ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
        }
        // Répété tant que le serveur n'a pas répondu (réseau instable)
        if (Date.now() >= prochain) { prochain = Date.now() + 1500; envoyer(coup); }
      };
      maj();
      minuteurs.push(setInterval(maj, 100));
    }

    // --- Pierre, feuille, ciseaux ---
    // La pierre est dessinée : beaucoup de téléphones n'ont pas cet emoji
    const PIERRE = '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M6 31 12 16l12-8 13 5 6 13-4 11-15 4-14-2z" fill="#98a2b3"/><path d="m12 16 12-8 13 5-9 7z" fill="#c9d0db"/><path d="m28 20 9-7 6 13-4 11-9-5z" fill="#747e90"/></svg>';
    const CIBLES = { pierre: ['Pierre', PIERRE], feuille: ['Feuille', '📄'], ciseaux: ['Ciseaux', '✂️'] };

    function pierreFeuille(v) {
      const cherche = `<ul class="pfc-cibles">${Object.entries(CIBLES).map(([c, [nom, image]]) => `<li data-cible="${c}"><b aria-hidden="true">${image}</b>${nom}</li>`).join('')}</ul>`;
      const choix = v.phase === 'choix';
      const cases = v.grille.map((c, i) => `<button type="button" class="pfc-case" data-c="${i}" ${choix ? '' : 'disabled'} aria-label="${CIBLES[c] ? CIBLES[c][0] : c}"
        data-coup="${esc(JSON.stringify({ type: 'toucher', numero: v.numero, case: i }))}">${CIBLES[c] ? CIBLES[c][1] : c}</button>`).join('');
      const titre = choix ? 'Trouve vite les 3 !' : { moi: 'Tu gagnes le point ! 🎉', autre: 'Point pour l’inconnu' }[v.gagnant] || 'Égalité !';
      return `${choix ? '<div class="jeu-chrono"><span></span></div>' : ''}<p class="jeu-question text-center mb-1" aria-live="polite">${titre}</p>${cherche}
        <div class="pfc-grille" data-numero="${v.numero}">${cases}</div><p class="jeu-info text-center" id="pfcInfo"></p>`;
    }

    // Seules les couleurs changent : la grille n'est jamais redessinée pendant qu'on touche
    function marquerPfc(v) {
      el.querySelectorAll('.pfc-case').forEach((b, i) => {
        const cible = !!CIBLES[v.grille[i]], touche = v.touches.includes(i);
        b.classList.toggle('juste', cible && touche);
        b.classList.toggle('faux', !cible && touche);
        b.classList.toggle('manque', cible && !touche && v.phase === 'resultat');
        if (touche) b.disabled = true;
      });
      el.querySelectorAll('[data-cible]').forEach((c) => c.classList.toggle('trouve', v.trouves.includes(c.dataset.cible)));
      el.querySelector('#pfcInfo').textContent = `Toi ${v.trouves.length}/3 · Inconnu ${v.autre_trouves}/3`;
    }

    // La case ratée se referme : c'est à chacun de s'en souvenir
    function refermer() {
      const c = el.querySelector('.morpion-case.apercu');
      if (c) minuteurs.push(setTimeout(() => {
        c.className = 'morpion-case fermee';
        c.textContent = '';
        c.setAttribute('aria-label', c.getAttribute('aria-label').replace(/,.*/, ', fermée'));
      }, 1800));
    }

    // --- Mots mêlés ---
    function casesEntre(cote, de, a) {
      const y1 = Math.floor(de / cote), x1 = de % cote, ey = Math.floor(a / cote) - y1, ex = (a % cote) - x1;
      const n = Math.max(Math.abs(ey), Math.abs(ex));
      if (!n || (ey && ex && Math.abs(ey) !== Math.abs(ex))) return [de];
      return Array.from({ length: n + 1 }, (_, k) => (y1 + (k * ey) / n) * cote + x1 + (k * ex) / n);
    }

    function grilleMots(v) {
      return `<div class="mots cote-${v.cote}" style="--cote:${v.cote}">${[...v.lettres].map((l, i) => `<span data-l="${i}">${l}</span>`).join('')}</div>
        <ul class="mots-liste">${v.mots.map((m) => `<li data-mot="${esc(m)}">${esc(m)}</li>`).join('')}</ul>`;
    }

    function marquerMots(v) {
      const lettres = el.querySelectorAll('.mots [data-l]');
      const peindre = (positions, classe) => Object.entries(positions).forEach(([mot, [de, a]]) => {
        casesEntre(v.cote, de, a).forEach((i) => lettres[i].classList.add(classe));
        el.querySelector(`[data-mot="${mot}"]`).classList.add(classe);
      });
      peindre(v.trouves, 'trouve');
      const info = el.querySelector('#motsInfo');
      if (info) info.textContent = `${Object.keys(v.trouves).length} / ${v.mots.length} mots trouvés`;
    }

    function mots(v) {
      el.querySelector('.jeu-corps').innerHTML = `<p class="jeu-info">Thème : <strong>${esc(v.theme)}</strong> · <span id="motsInfo" aria-live="polite"></span></p>${grilleMots(v)}
        <p class="jeu-info">Glisse sur le mot, ou touche sa première puis sa dernière lettre.</p><button type="button" class="btn btn-jk-ghost btn-sm" data-coup='{"type":"abandonner"}' data-confirme="Abandonner cette partie ?">Abandonner</button>`;
      const grille = el.querySelector('.mots'), lettres = [...grille.children];
      let depart = null, fin = null, glisse = false;
      const choisir = () => {
        const c = depart === null ? [] : casesEntre(v.cote, depart, fin);
        lettres.forEach((l, i) => l.classList.toggle('choisie', c.includes(i)));
      };
      const sous = (e) => {
        const l = document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-l]');
        return l && grille.contains(l) ? Number(l.dataset.l) : null;
      };
      const valider = () => {
        if (casesEntre(v.cote, depart, fin).length > 1) envoyer({ type: 'trouver', de: depart, a: fin });
        depart = null;
        choisir();
      };
      grille.addEventListener('pointerdown', (e) => {
        const i = sous(e);
        if (i === null) return;
        e.preventDefault();
        grille.setPointerCapture(e.pointerId);
        glisse = true;
        if (depart === null) depart = i;
        fin = i;
        choisir();
      });
      grille.addEventListener('pointermove', (e) => {
        const i = glisse ? sous(e) : null;
        if (i !== null && i !== fin) { fin = i; choisir(); }
      });
      grille.addEventListener('pointerup', () => {
        glisse = false;
        // Un simple toucher garde la première lettre, le toucher suivant termine le mot
        if (depart !== null && fin !== depart) valider();
      });
      grille.addEventListener('pointercancel', () => { glisse = false; depart = null; choisir(); });
      marquerMots(v);
    }

    const duree = (s) => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`);

    function actionVerite(v) {
      if (v.phase === 'choix') {
        return v.mon_tour
          ? `<p class="jeu-question text-center">À toi : action ou vérité ?</p><div class="aov-choix">
              <button type="button" class="aov action" data-coup='{"type":"choisir","valeur":"action"}'><b aria-hidden="true">🔥</b>Action<small>Relève un défi</small></button>
              <button type="button" class="aov verite" data-coup='{"type":"choisir","valeur":"verite"}'><b aria-hidden="true">💬</b>Vérité<small>Réponds franchement</small></button></div>`
          : attente('L’autre choisit entre action et vérité…');
      }
      const action = v.genre === 'action';
      const tete = `<p class="jeu-info">${action ? '🔥 Action' : '💬 Vérité'} — ${v.mon_tour ? 'pour toi' : 'pour l’autre'}</p><p class="jeu-question">${esc(v.texte)}</p>`;
      const reponse = v.reponse ? `<blockquote class="aov-reponse"><small>${v.mon_tour ? 'Ta réponse' : 'Sa réponse'}</small>${esc(v.reponse)}</blockquote>` : '';
      const passer = bouton('Passer', { type: 'passer' }, 'btn btn-jk-ghost btn-sm');
      if (v.mon_tour) {
        if (v.reponse) return tete + reponse + attente('C’est envoyé ! L’autre va valider.');
        return `${tete}<form class="jeu-ecrire"><textarea class="form-control" name="texte" rows="2" maxlength="500" required
            aria-label="Ta réponse" placeholder="${action ? 'Raconte ce que tu as fait…' : 'Écris ta réponse ici…'}"></textarea>
          <div class="jeu-actions"><button class="btn btn-jk btn-sm">Envoyer ma réponse</button>${passer}</div></form>`;
      }
      if (v.reponse) return `${tete}${reponse}<div class="jeu-actions">${bouton('Valider ✅', { type: 'valider' })}</div>`;
      return tete + attente('L’autre écrit sa réponse…');
    }

    // Le Memory se joue dans le navigateur ; seul le résultat est envoyé
    function memory(v) {
      el.querySelector('.jeu-corps').innerHTML =
        `${v.duree ? '<div class="jeu-chrono"><span></span></div>' : ''}<p class="jeu-info mem-info"><span id="memInfo">0 coup</span><strong id="memTemps"></strong></p><div class="memory memory-${esc(v.niveau)}">${v.cartes.map((c, i) =>
          `<button type="button" class="memory-carte" data-i="${i}" aria-label="Carte ${i + 1}, cachée"><span class="dos">J</span><span class="face">${c[0]}<small>${esc(c[1])}</small></span></button>`).join('')}</div>`;
      let ouvertes = [], coups = 0, trouvees = 0, bloque = false;
      const bilan = { type: 'temps', coups: 0, trouvees: 0 }; // tenu à jour, envoyé si le temps est fini
      if (v.duree) decompte(v, bilan, v.duree * 300, el.querySelector('#memTemps'));
      el.querySelector('.memory').addEventListener('click', (e) => {
        const carte = e.target.closest('.memory-carte');
        if (!carte || bloque || carte.classList.contains('ouverte')) return;
        carte.classList.add('ouverte');
        carte.setAttribute('aria-label', v.cartes[carte.dataset.i][1]);
        ouvertes.push(carte);
        if (ouvertes.length < 2) { sons.jouer('carte'); return; }
        coups += 1;
        bilan.coups = coups;
        el.querySelector('#memInfo').textContent = `${coups} coup${coups > 1 ? 's' : ''}`;
        const [a, b] = ouvertes;
        ouvertes = [];
        if (v.cartes[a.dataset.i][0] === v.cartes[b.dataset.i][0]) {
          a.classList.add('trouvee'); b.classList.add('trouvee');
          sons.jouer('bon');
          trouvees += 1;
          bilan.trouvees = trouvees;
          if (trouvees === v.cartes.length / 2) {
            arreter();
            const gagner = () => envoyer({ type: 'fini', coups, trouvees });
            setTimeout(gagner, 700);
            minuteurs.push(setInterval(gagner, 3000)); // répété si le réseau a coupé
          }
        } else {
          sons.jouer('rate');
          bloque = true;
          setTimeout(() => {
            [a, b].forEach((c) => {
              c.classList.remove('ouverte');
              c.setAttribute('aria-label', `Carte ${Number(c.dataset.i) + 1}, cachée`);
            });
            bloque = false;
          }, 900);
        }
      });
    }

    const messageCompat = (p) => (p >= 80 ? 'Vous êtes faits pour vous entendre ! 💜' : p >= 60 ? 'Très bonne entente ! 😍'
      : p >= 40 ? 'Il y a un bon feeling 😊' : p >= 20 ? 'Vous êtes différents, et c’est intéressant 😄' : 'Les opposés s’attirent… peut-être ! 😂');

    function fin(vue, v) {
      let titre, detail = `${v.score.moi} – ${v.score.autre}`;
      if (v.moteur === 'compat') { titre = `${v.pourcentage} %`; detail = `compatibles — ${v.communs} réponses en commun sur ${v.total}`; }
      else if (v.moteur === 'preferes') { titre = `${v.communs} choix en commun sur ${v.total}`; detail = v.communs >= 5 ? 'Vous vous ressemblez !' : 'Les opposés s’attirent !'; }
      else if (v.moteur === 'aov') { titre = 'Partie terminée !'; detail = `Défis réussis : toi ${v.score.moi}, l’autre ${v.score.autre}`; }
      else if (v.moteur === 'memory') {
        const paires = v.cartes.length / 2;
        titre = v.gagne ? 'Bravo, tout est trouvé ! 🎉' : '⏰ Temps écoulé !';
        detail = v.gagne ? `${v.coups} coups pour ${paires} paires` : `Tu as trouvé ${v.trouvees} paire${v.trouvees > 1 ? 's' : ''} sur ${paires}`;
      }
      else if (v.moteur === 'mots') {
        const n = Object.keys(v.trouves).length;
        titre = n === v.mots.length ? 'Bravo, tout est trouvé !' : 'Partie abandonnée';
        detail = `${n} / ${v.mots.length} mots en ${duree(v.duree)}`;
      } else if (v.solo) { titre = v.score.moi >= 8 ? 'Excellent !' : v.score.moi >= 5 ? 'Bien joué !' : 'Tu feras mieux la prochaine fois !'; detail = `${v.score.moi} / ${v.total}`; }
      else titre = { gagne: 'Tu as gagné ! 🏆', perdu: 'L’inconnu a gagné', egalite: 'Égalité !' }[v.resultat];
      const reste = v.moteur === 'morpion' ? morpion(v) : v.moteur === 'mots' ? grilleMots(v)
        : v.moteur === 'compat' ? `<div class="compat-barre"><span style="width:${v.pourcentage}%"></span></div><p class="jeu-question text-center">${messageCompat(v.pourcentage)}</p>` : '';
      const n = vue.restantes;
      const promo = n == null ? '' : `<p class="jeu-info">${n ? `Tu peux encore jouer ${n} fois aujourd’hui.` : 'Tu as fini de jouer pour aujourd’hui. Reviens demain, ou <a href="/premium/" target="_blank" rel="noopener">abonne-toi</a> pour jouer sans limite.'}</p>`;
      return `<div class="jeu-fin${v.moteur === 'compat' ? ' compat' : ''}"><p class="jeu-titre-fin">${esc(titre)}</p><p class="jeu-score-fin">${esc(detail)}</p></div>${reste}${promo}<div class="jeu-actions">${actionsFin(vue)}</div>`;
    }

    function sonFin(v) {
      if (['compat', 'preferes', 'aov'].includes(v.moteur)) return 'gagne'; // ni gagnant ni perdant
      if (v.moteur === 'memory') return v.gagne ? 'gagne' : 'perdu';
      if (v.moteur === 'mots') return Object.keys(v.trouves).length === v.mots.length ? 'gagne' : 'perdu';
      if (v.solo) return v.score.moi >= 5 ? 'gagne' : 'perdu';
      return { gagne: 'gagne', perdu: 'perdu', egalite: 'egalite' }[v.resultat];
    }

    function sonner(vue, v) {
      const etape = `${vue.id}/${v.phase}/${v.index ?? ''}`, avant = precedent;
      precedent = etape;
      // Rien au premier affichage : une page rechargée ne rejoue pas le dernier son
      if (avant === null || avant === etape) return;
      if (v.phase === 'fini') sons.jouer(sonFin(v));
      else if (v.phase === 'correction' && v.bonne != null) sons.jouer(v.ma_reponse === v.bonne ? 'bon' : 'rate');
    }

    function afficher(vue) {
      const v = vue.etat;
      const { restant, restant_partie: _, ...stable } = v;
      const nouvelle = JSON.stringify([vue.id, stable]);
      if (nouvelle === signature) return; // rien de neuf : on garde la saisie en cours
      signature = nouvelle;
      sonner(vue, v);
      // Un mot trouvé ne doit pas couper le glissé en cours
      if (v.moteur === 'mots' && v.phase === 'jeu' && el.querySelector('.mots')) { marquerMots(v); return; }
      if (v.moteur === 'pfc' && v.phase === 'choix' && el.querySelector(`.pfc-grille[data-numero="${v.numero}"]`)) { marquerPfc(v); return; }
      arreter();
      const score = !v.solo && ['quiz', 'vf', 'calcul', 'aov', 'morpion', 'pfc'].includes(v.moteur) && !['fini', 'annonce'].includes(v.phase)
        ? `<span>Toi ${v.score.moi} – ${v.score.autre} Inconnu</span>` : '';
      const avance = v.total && v.phase !== 'fini' ? `<span>${v.index + 1}/${v.total}</span>`
        : v.moteur === 'morpion' && v.phase === 'jeu' ? '<strong id="morpionTemps"></strong>' : '';
      el.innerHTML = `<div class="jeu-entete"><strong>${esc(vue.jeu.icone)} ${esc(vue.jeu.nom)}</strong>
        <span class="jeu-suivi">${score}${avance}<button type="button" class="jeu-son" data-son aria-label="${etatSon()[1]}" title="${etatSon()[1]}">${etatSon()[0]}</button></span></div><div class="jeu-corps"></div>`;
      const corps = el.querySelector('.jeu-corps');
      if (v.phase === 'annonce') { corps.innerHTML = annonce(v); }
      else if (v.phase === 'fini') { corps.innerHTML = fin(vue, v); if (v.moteur === 'mots') marquerMots(v); }
      else if (v.moteur === 'morpion') { corps.innerHTML = morpion(v); refermer(); minuteursMorpion(v); }
      else if (v.moteur === 'pfc') { corps.innerHTML = pierreFeuille(v); marquerPfc(v); decompte(v, { type: 'temps', numero: v.numero }, 1500); }
      else if (v.moteur === 'mots') mots(v);
      else if (v.moteur === 'aov') corps.innerHTML = actionVerite(v);
      else if (v.moteur === 'memory') memory(v);
      else { corps.innerHTML = question(v); lancerMinuteurs(v); }
    }

    return { afficher, vider() { arreter(); signature = null; precedent = null; el.innerHTML = ''; } };
  }

  return { creer, esc };
})();
