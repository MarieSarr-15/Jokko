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
