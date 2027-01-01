/* Jokkoo — demande l'autorisation des notifications, puis enregistre ce téléphone. */
(function () {
  const el = document.getElementById('notifs'), texte = document.getElementById('notifsTexte');
  const oui = document.getElementById('notifsOui');
  const PAUSE = 7 * 24 * 3600 * 1000;
  const montrer = () => el.classList.remove('d-none');
  const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const appli = navigator.standalone || window.matchMedia('(display-mode: standalone)').matches;
  const memoire = { lire: () => { try { return Number(localStorage.getItem('notifsPlusTard')) || 0; } catch { return 0; } } };

  function octets(b64) {
    const s = atob((b64 + '='.repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(s, (c) => c.charCodeAt(0));
  }
  async function enregistrer() {
    const sw = await navigator.serviceWorker.register('/sw.js');
    await navigator.serviceWorker.ready;
    const cle = octets(el.dataset.cle);
    let abo = await sw.pushManager.getSubscription();
    // Abonné avec une ancienne clé du site : ses notifications n'arriveraient plus
    const ancienne = abo?.options?.applicationServerKey;
    if (ancienne && String(new Uint8Array(ancienne)) !== String(cle)) { await abo.unsubscribe(); abo = null; }
    abo = abo || await sw.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: cle });
    const r = await fetch(el.dataset.url, {
      method: 'POST', body: JSON.stringify(abo), headers: { 'Content-Type': 'application/json', 'X-CSRFToken': window.JokkooCompte.csrf() },
    });
    if (!r.ok) throw new Error(r.status);
  }

  document.getElementById('notifsNon').addEventListener('click', () => {
    try { localStorage.setItem('notifsPlusTard', Date.now()); } catch { /* navigation privée */ }
    el.classList.add('d-none');
  });
  oui.addEventListener('click', async () => {
    oui.disabled = true;
    try {
      if (await Notification.requestPermission() !== 'granted') {
        texte.textContent = 'Les notifications sont bloquées. Tu peux les autoriser dans les réglages de ton navigateur, à la page de Jokkoo.';
        oui.classList.add('d-none');
        return;
      }
      texte.textContent = 'Un instant…';
      await enregistrer();
      texte.textContent = '✅ C’est activé ! Tu seras prévenu quand on t’écrit.';
      oui.classList.add('d-none');
      document.getElementById('notifsNon').textContent = 'Fermer';
    } catch {
      texte.textContent = 'Ça n’a pas marché. Vérifie ta connexion et réessaie.';
      oui.disabled = false;
    }
  });

  const recent = Date.now() - memoire.lire() < PAUSE;
  if (iphone && !appli) {
    if (recent) return;
    document.getElementById('notifsIphone').classList.remove('d-none');
    texte.textContent = 'Sur iPhone, il faut d’abord mettre Jokkoo sur ton écran d’accueil :';
    oui.classList.add('d-none');
    montrer();
  } else if ('serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window) {
    if (Notification.permission === 'granted') enregistrer().catch(() => {});
    else if (Notification.permission === 'default' && !recent) montrer();
  }
})();
