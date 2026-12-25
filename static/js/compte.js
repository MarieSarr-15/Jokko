/* Jokkoo — fenêtre de connexion : s'ouvre quand il faut un compte, puis reprend l'action demandée. */
window.JokkooCompte = (function () {
  const el = document.getElementById('compteModal');
  if (!el) return { ouvrir: null }; // déjà connecté

  const modal = bootstrap.Modal.getOrCreateInstance(el);
  const formulaires = [...el.querySelectorAll('form')];
  let apres = null, annule = null, reussi = false;

  function montrer(nom) {
    formulaires.forEach((f) => { f.hidden = f.dataset.vue !== nom; });
    el.querySelectorAll('[data-vers]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.vers === nom));
    formulaires.find((f) => !f.hidden).querySelector('input:not([type=hidden])').focus();
  }

  function ouvrir(options = {}) {
    apres = options.apres || (() => location.reload());
    annule = options.annule || null;
    modal.show();
  }

  el.addEventListener('shown.bs.modal', () => montrer('inscription'));
  el.addEventListener('hidden.bs.modal', () => { if (!reussi && annule) annule(); });
  el.addEventListener('click', (e) => {
    const vers = e.target.closest('[data-vers]');
    if (vers) montrer(vers.dataset.vers);
  });

  formulaires.forEach((f) => f.addEventListener('submit', async (e) => {
    e.preventDefault();
    const bouton = f.querySelector('[type=submit]'), erreur = f.querySelector('.compte-erreur');
    bouton.disabled = true;
    erreur.textContent = '';
    try {
      const r = await fetch(f.action, {
        method: 'POST', body: new FormData(f), headers: { 'X-Requested-With': 'fetch' },
      });
      const data = await r.json();
      if (r.ok) {
        reussi = true;
        // Le jeton de sécurité change à la connexion : on le remplace partout
        document.querySelectorAll('[name=csrfmiddlewaretoken]').forEach((i) => { i.value = data.csrf; });
        modal.hide();
        apres();
        return;
      }
      erreur.textContent = data.erreurs.join(' ');
    } catch {
      erreur.textContent = 'Ça n’a pas marché. Vérifie ta connexion et réessaie.';
    }
    bouton.disabled = false;
  }));

  // Formulaires et boutons qui demandent un compte
  document.querySelectorAll('form[data-compte]').forEach((f) => f.addEventListener('submit', (e) => {
    if (reussi) return;
    e.preventDefault();
    const choix = e.submitter;
    ouvrir({ apres: () => f.requestSubmit(choix) });
  }));
  document.querySelectorAll('button[data-compte]').forEach((b) => b.addEventListener('click', () => ouvrir()));

  return { ouvrir };
})();
