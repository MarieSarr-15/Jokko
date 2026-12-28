import json
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.membres import Refus
from accounts.models import Utilisateur
from moderation.models import Signalement
from subscriptions.models import Abonnement

from . import services
from .consumers import SalonConsumer
from .models import MessageSalon


def personne(nom, abonne=False, **plus):
    u = Utilisateur.objects.create_user(nom, pseudonyme=f'PSEUDO-{nom}', **plus)
    if abonne:
        Abonnement.objects.create(utilisateur=u, est_actif=True, date_debut=timezone.now(), date_fin=timezone.now() + timedelta(days=30))
    return u


class RegleTests(TestCase):
    def setUp(self):
        self.a, self.b, self.vip = personne('a'), personne('b'), personne('vip', abonne=True)

    def test_deux_salons_ouverts_et_quatre_pour_les_abonnes(self):
        ouverts = {c for c in services.SALONS if services.peut_entrer(c, self.a)}
        self.assertEqual(ouverts, {'amitie', 'humour'})
        self.assertEqual({c for c in services.SALONS if services.peut_entrer(c, AnonymousUser())}, ouverts)
        self.assertEqual(sum(services.peut_entrer(c, self.vip) for c in services.SALONS), 6)
        self.assertRedirects(self.client.get('/salons/amour/'), reverse('subscriptions:premium'))
        self.assertEqual(self.client.get('/salons/amitie/').status_code, 200)
        self.assertEqual(self.client.get('/salons/rien/').status_code, 404)
        self.assertContains(self.client.get('/salons/'), 'Réservé aux abonnés', count=4)
        self.client.force_login(self.vip)
        self.assertNotContains(self.client.get('/salons/'), 'Réservé aux abonnés')
        with self.assertRaises(Refus) as r:
            services.ecrire('amour', self.a, 'salut')
        self.assertTrue(r.exception.premium)

    def test_dix_messages_par_jour_tous_salons_ensemble(self):
        for i in range(10):
            services.ecrire('amitie' if i % 2 else 'humour', self.a, f'm{i}')
        services.supprimer(MessageSalon.objects.first())        # effacer ne rend pas un message
        with self.assertRaises(Refus) as r:
            services.ecrire('amitie', self.a, 'encore')
        self.assertTrue(r.exception.premium)
        MessageSalon.objects.update(cree_le=timezone.now() - timedelta(days=1))   # le lendemain
        services.ecrire('amitie', self.a, 'encore')
        for i in range(12):
            services.ecrire('debats', self.vip, f'v{i}')
        self.assertIsNone(services.restants(self.vip))

    def test_numero_garde_et_pseudo_cache(self):
        for user in (self.a, self.b, self.a):
            services.ecrire('amitie', user, 'x')
        self.assertEqual([m['numero'] for m in services.historique('amitie')], [1, 2, 1])
        self.assertNotIn('PSEUDO', json.dumps(services.historique('amitie')))

    def test_refus(self):
        for contenu in ('', '   ', 'x' * 501, None, 5):
            with self.assertRaises(Refus):
                services.ecrire('amitie', self.a, contenu)
        with self.assertRaises(Refus) as r:
            services.ecrire('amitie', AnonymousUser(), 'x')
        self.assertTrue(r.exception.connexion)

    def test_admin_supprime_bloque_et_debloque(self):
        from moderation.services import signaler_salon
        m = services.ecrire('amitie', self.a, 'insulte')
        for _ in range(2):                                       # compte une seule fois
            signaler_salon(self.b, 'amitie', m.pk)
        signaler_salon(self.vip, 'amitie', m.pk)
        with self.assertRaises(Refus):
            signaler_salon(self.a, 'amitie', m.pk)
        self.assertEqual(Signalement.objects.count(), 2)
        s = Signalement.objects.first()
        url = reverse('moderation:decider', args=[s.pk])
        self.client.force_login(self.b)
        self.assertEqual(self.client.post(url, {'choix': 'bloquer'}).status_code, 404)
        chef = Utilisateur.objects.create_superuser('chef', pseudonyme='CHEF')
        self.client.force_login(chef)
        page = reverse('payments:tableau') + '?vue=membres'
        self.assertNotContains(self.client.get(page), 'insulte')
        self.assertRedirects(self.client.post(url, {'choix': 'bloquer'}), page)
        self.assertEqual(services.historique('amitie'), [])
        self.assertFalse(Signalement.objects.filter(statut='nouveau').exists())
        with self.assertRaises(Refus):                           # même avec une page déjà ouverte
            services.ecrire('amitie', self.a, 'encore')
        self.assertContains(self.client.get(page), 'Personnes bloquées')
        self.client.post(reverse('moderation:debloquer', args=[self.a.pk]))
        services.ecrire('amitie', self.a, 'pardon')


class TempsReelTests(TransactionTestCase):
    def test_groupe(self):
        a, b, vip = personne('a'), personne('b'), personne('vip', abonne=True)

        def ouvrir(user, code='amitie', invite='g'):
            c = WebsocketCommunicator(SalonConsumer.as_asgi(), '/')
            c.scope.update(url_route={'kwargs': {'code': code}}, session={'guest_id': invite}, user=user)
            return c

        async def lire(c, genre):
            while True:
                m = await c.receive_json_from(timeout=5)
                if m['type'] == genre:
                    return m

        async def scenario():
            for user, code in ((a, 'amour'), (AnonymousUser(), 'debats'), (vip, 'rien')):
                self.assertFalse((await ouvrir(user, code).connect())[0])
            ca, cb, invite = ouvrir(a), ouvrir(b), ouvrir(AnonymousUser())
            for c in (ca, cb, invite):
                self.assertTrue((await c.connect())[0])
            self.assertEqual((await lire(ca, 'historique'))['restants'], 10)
            while (await lire(ca, 'compte'))['nombre'] != 3:
                pass
            await ca.send_json_to({'action': 'message', 'contenu': 'Bonjour'})
            self.assertEqual((await lire(ca, 'restants'))['restants'], 9)
            pour_a, pour_b = await lire(ca, 'message'), await lire(cb, 'message')
            self.assertEqual((pour_a['message']['moi'], pour_b['message']['moi']), (True, False))
            self.assertEqual(set(pour_b['message']), {'id', 'numero', 'contenu', 'heure', 'moi'})
            await ca.send_json_to({'action': 'message', 'contenu': 'trop vite'})
            self.assertIn('Doucement', (await lire(ca, 'refus'))['message'])
            await invite.send_json_to({'action': 'message', 'contenu': 'moi aussi'})
            self.assertTrue((await lire(invite, 'refus'))['connexion'])
            await cb.send_json_to({'action': 'signaler', 'id': pour_b['message']['id']})
            await lire(cb, 'info')
            await invite.disconnect()
            while (await lire(ca, 'compte'))['nombre'] != 2:
                pass
            for c in (ca, cb):
                await c.disconnect()

        async_to_sync(scenario)()
        self.assertEqual(services.nombre('amitie'), 0)
        self.assertEqual(Signalement.objects.get().signale_user, a)
