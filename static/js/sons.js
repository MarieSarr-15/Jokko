/* Jokkoo — petits sons des jeux, fabriqués par le navigateur (aucun fichier à télécharger) */
window.JokkooSons = (function () {
  const CLE = 'jokkooSon';
  const Contexte = window.AudioContext || window.webkitAudioContext;
  // [fréquence, départ, durée, volume, timbre]
  const SONS = {
    carte: [[620, 0, 0.06, 0.08, 'triangle']],
    bon: [[660, 0, 0.12, 0.16, 'sine'], [990, 0.1, 0.22, 0.16, 'sine']],
    rate: [[260, 0, 0.14, 0.13, 'triangle'], [196, 0.12, 0.24, 0.13, 'triangle']],
    gagne: [[523, 0, 0.14, 0.15, 'triangle'], [659, 0.12, 0.14, 0.15, 'triangle'], [784, 0.24, 0.14, 0.15, 'triangle'], [1047, 0.36, 0.45, 0.17, 'triangle']],
    perdu: [[392, 0, 0.2, 0.13, 'triangle'], [330, 0.18, 0.2, 0.13, 'triangle'], [262, 0.36, 0.42, 0.13, 'triangle']],
    egalite: [[523, 0, 0.16, 0.13, 'sine'], [523, 0.18, 0.26, 0.13, 'sine']],
  };
  let ctx = null, actif = true;
  try { actif = localStorage.getItem(CLE) !== 'non'; } catch { /* stockage bloqué : son allumé */ }

  // Les téléphones n'autorisent le son qu'après un toucher
  function reveiller() {
    if (!actif || !Contexte) return;
    try {
      ctx = ctx || new Contexte();
      if (ctx.state !== 'running') ctx.resume().catch(() => {});
    } catch { ctx = null; }
  }
  ['touchend', 'click', 'keydown'].forEach((e) => document.addEventListener(e, reveiller, { capture: true, passive: true }));

  function emettre(nom) {
    const debut = ctx.currentTime + 0.01;
    SONS[nom].forEach(([frequence, depart, duree, volume, timbre]) => {
      const o = ctx.createOscillator(), g = ctx.createGain(), t = debut + depart;
      o.type = timbre;
      o.frequency.value = frequence;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(volume, t + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t + duree);
      o.connect(g).connect(ctx.destination);
      o.start(t);
      o.stop(t + duree + 0.02);
    });
  }

  function jouer(nom) {
    if (!actif || !ctx || !SONS[nom]) return;
    if (ctx.state === 'running') { emettre(nom); return; }
    const demande = Date.now();
    // Un son en retard ne sert plus à rien
    ctx.resume().then(() => { if (actif && Date.now() - demande < 400) emettre(nom); }).catch(() => {});
  }

  function basculer() {
    actif = !actif;
    try { localStorage.setItem(CLE, actif ? 'oui' : 'non'); } catch { /* choix gardé pour cette page */ }
    reveiller();
    jouer('bon');
    return actif;
  }

  return { jouer, basculer, estActif: () => actif };
})();
