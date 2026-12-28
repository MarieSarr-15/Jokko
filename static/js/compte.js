/* Jokkoo — le compte : un pseudo donné tout seul pour jouer, un mail seulement pour l'abonnement. */
window.JokkooCompte = (function () {
  const csrf = () => document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || '';

  // Le jeton de sécurité change quand le compte arrive, même dans un autre onglet : on prend toujours le dernier
  document.addEventListener('submit', (e) => {
    const f = e.target, jeton = f.querySelector('[name=csrfmiddlewaretoken]');
    if (jeton && csrf()) jeton.value = csrf();
    // Un double clic ne doit pas donner deux comptes
    if (f.dataset.uneFois === undefined) return;
    if (Date.now() - Number(f.dataset.uneFois || 0) < 2000) e.preventDefault();
    else f.dataset.uneFois = Date.now();
  }, true);

  // Donne un pseudo à ce téléphone, sans rien demander, puis reprend l'action
  let demande = false, enDepart = false;
  window.addEventListener('beforeunload', () => { enDepart = true; });
  async function pseudo(apres) {
    if (demande) return;
    demande = true;
    try {
      const r = await fetch(document.body.dataset.pseudo, { method: 'POST', headers: { 'X-CSRFToken': csrf() } });
      if (!r.ok) throw new Error(r.status);
      apres(await r.json());
    } catch {
      if (!enDepart) window.alert('Ça n’a pas marché. Vérifie ta connexion et réessaie.');
    }
    demande = false;
  }

  const el = document.getElementById('compteModal');
  if (!el) return { pseudo, csrf }; // il a déjà donné son mail

  const modal = bootstrap.Modal.getOrCreateInstance(el);
  const formulaires = [...el.querySelectorAll('form')];
  let vue = 'inscription';

  function montrer(nom) {
    formulaires.forEach((f) => { f.hidden = f.dataset.vue !== nom; });
    el.querySelectorAll('[data-vers]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.vers === nom));
    formulaires.find((f) => !f.hidden).querySelector('input:not([type=hidden])').focus();
  }

  el.addEventListener('shown.bs.modal', () => montrer(vue));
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
        location.reload();
        return;
      }
      erreur.textContent = data.erreurs.join(' ');
    } catch {
      erreur.textContent = 'Ça n’a pas marché. Vérifie ta connexion et réessaie.';
    }
    bouton.disabled = false;
  }));

  document.querySelectorAll('button[data-compte]').forEach((b) => b.addEventListener('click', () => {
    vue = b.dataset.compte || 'inscription';
    modal.show();
  }));

  return { pseudo, csrf };
})();
