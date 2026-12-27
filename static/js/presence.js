/* Petit signal « je suis en ligne », sans nom ni message. */
(function () {
  const adresse = document.body.dataset.presence;
  function lieu() {
    if (document.querySelector('.jeu-entete') && !document.querySelector('.jeu-fin')) return 'jeu';
    return document.body.dataset.lieu || '';
  }
  function signaler() {
    fetch(adresse, { method: 'POST', body: new URLSearchParams({ lieu: lieu() }) }).catch(() => {});
  }
  setTimeout(signaler, 1500);
  setInterval(signaler, 30000);
  // Retour sur la page après une pause (téléphone verrouillé, autre application)
  document.addEventListener('visibilitychange', () => { if (!document.hidden) signaler(); });
})();

/* Annonce « Tu as un message mystère » en haut des pages, pour les membres. */
(function () {
  const lien = document.getElementById('mystereAnnonce');
  if (!lien) return;
  async function regarder() {
    if (document.hidden) return;
    try {
      const r = await fetch(lien.dataset.etat);
      if (!r.ok) return;
      const etat = await r.json();
      lien.querySelector('span').textContent = etat.texte;
      lien.classList.toggle('d-none', !etat.texte);
      document.dispatchEvent(new CustomEvent('mystere', { detail: etat }));
    } catch { /* coupure réseau : on regardera au prochain tour */ }
  }
  regarder();
  setInterval(regarder, 20000);
  document.addEventListener('visibilitychange', regarder);
})();
