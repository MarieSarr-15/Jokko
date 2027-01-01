/* Jokkoo — reçoit les notifications, même quand le site est fermé. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('push', (e) => {
  let d = {};
  try { d = e.data.json(); } catch { /* notification vide */ }
  e.waitUntil(self.registration.showNotification('Jokkoo', {
    body: d.texte || 'Tu as du nouveau',
    tag: d.sujet || 'jokkoo',
    renotify: true,
    icon: '{{ icone }}',
    data: { adresse: d.adresse || '/amis/' },
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const adresse = new URL(e.notification.data.adresse, self.location.origin).href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((pages) => {
    const ouverte = pages.find((p) => p.url.split('?')[0] === adresse);
    return ouverte ? ouverte.focus() : self.clients.openWindow(adresse);
  }));
});
