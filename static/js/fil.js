/* Jokkoo — le fil avec le serveur (discussion et salons) : se reconnecte seul, sans recharger la page. */
window.JokkooFil = function ({ adresse, recevoir, statut }) {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const PING = 25000, REPONSE = 6000, DISCRET = 10000;
  let ws = null, essais = 0, prochain = null, attente = null, alerte = null, fini = false;

  function detacher() {
    if (!ws) return;
    ws.onopen = ws.onmessage = ws.onclose = null;
    ws.close();
    ws = null;
  }

  function coupe() {
    clearTimeout(attente);
    attente = null;
    detacher();
    if (fini) return;
    // Une petite coupure ne se voit pas
    if (!alerte) alerte = setTimeout(() => statut(false), DISCRET);
    clearTimeout(prochain);
    prochain = setTimeout(connecter, Math.min(500 * 2 ** essais, 5000));
    essais += 1;
  }

  function connecter() {
    clearTimeout(prochain);
    if (fini || ws) return;
    ws = new WebSocket(`${proto}://${location.host}${adresse()}`);
    // Ouverture trop longue : le réseau a sûrement changé, on recommence
    attente = setTimeout(coupe, 12000);
    ws.onopen = () => {
      clearTimeout(attente);
      clearTimeout(alerte);
      attente = alerte = null;
      essais = 0;
      statut(true);
    };
    ws.onmessage = (ev) => {
      clearTimeout(attente);
      attente = null;
      const data = JSON.parse(ev.data);
      if (data.type !== 'pong') recevoir(data);
    };
    ws.onclose = coupe;
  }

  // Garde le fil ouvert, et remarque un fil mort que le navigateur croit encore bon
  function verifier() {
    if (fini) return;
    if (!ws) { essais = 0; connecter(); return; }
    if (ws.readyState !== 1 || attente) return;
    ws.send('{"action":"ping"}');
    attente = setTimeout(coupe, REPONSE);
  }
  setInterval(verifier, PING);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) verifier(); });
  window.addEventListener('online', verifier);
  // Page quittée : certains navigateurs gardent le fil ouvert, et on semblerait encore là
  window.addEventListener('pagehide', () => { clearTimeout(prochain); clearTimeout(attente); attente = null; detacher(); });
  window.addEventListener('pageshow', (e) => { if (e.persisted) verifier(); });
  connecter();

  return {
    envoyer(objet) {
      if (!ws || ws.readyState !== 1) return false;
      ws.send(JSON.stringify(objet));
      return true;
    },
    arreter() { fini = true; clearTimeout(prochain); clearTimeout(attente); clearTimeout(alerte); detacher(); },
  };
};
