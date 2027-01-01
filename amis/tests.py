from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from accounts.membres import Refus
from accounts.models import Utilisateur
from accounts.services import fusionner
from chat.consumers import ChatConsumer
from chat.models import Discussion, Message
from matching.services import rejoindre_file
from moderation.models import Blocage
from salons.tests import personne

from . import services
from .models import Amitie


def discussion(a, b, statut='active', depuis=None):
    d = Discussion.objects.create(participant1_user=a, participant2_user=b, statut=statut,
                                  terminee_le=timezone.now() - depuis if depuis else None)
    Message.objects.create(discussion=d, auteur_user=a, contenu='salut')
    return d


def amis(a, b):
    d = discussion(a, b)
    services.demander(d, a)
    services.accepter(d, b)
    d.refresh_from_db()
    return d


class AmisTests(TestCase):
    def setUp(self):
        self.awa, self.ali, self.vip = personne('awa'), personne('ali'), personne('vip', abonne=True)

    def page(self, user, adresse='/amis/'):
        self.client.force_login(user)
        return self.client.get(adresse)

    def test_deux_inconnus_sans_compte(self):
        a, b = self.client_class(), self.client_class()
        a.get('/'), b.get('/')
        d = Discussion.objects.create(participant1_guest=a.session['guest_id'], participant2_guest=b.session['guest_id'])
        Message.objects.create(discussion=d, auteur_guest=a.session['guest_id'], contenu='coucou')
        self.assertContains(b.get(f'/chat/{d.pk}/'), 'data-etat="rien"')
        b.post(f'/chat/{d.pk}/suivant/')                                       # parti trop vite
        self.assertContains(b.get('/amis/'), 'coucou')
        url = f'/amis/{d.pk}/'
        self.assertEqual(self.client.post(url + 'demander/').status_code, 404)  # un étranger
        r = b.post(url + 'demander/', headers={'X-Requested-With': 'fetch'})
        self.assertEqual(r.json()['etat'], 'envoyee')
        pseudo = Utilisateur.objects.get(sans_mail=True).pseudonyme
        self.assertIn(pseudo, a.get('/amis/etat/').json()['texte'])
        self.assertContains(a.get('/amis/'), 'veut t’ajouter')
        self.assertRedirects(a.post(url + 'accepter/'), f'/chat/{d.pk}/')
        self.assertContains(a.get(f'/chat/{d.pk}/'), 'coucou')                 # rien n'est perdu
        self.assertIn('a accepté', b.get('/amis/etat/').json()['texte'])
        self.assertContains(b.get('/amis/'), 'ami-droite')
        self.assertEqual(b.get('/amis/etat/').json()['texte'], '')
        b.post(f'/chat/{d.pk}/suivant/')                                       # entre amis, partir ne ferme rien
        b.get(f'/chat/{d.pk}/quitter/')
        d.refresh_from_db()
        self.assertEqual(d.statut, 'active')

    def test_refus_discret_puis_oui(self):
        d = discussion(self.awa, self.ali)
        services.demander(d, self.awa)
        with self.assertRaises(Refus):
            services.accepter(d, self.awa)                                     # pas à sa place
        services.refuser(d, self.awa, '')
        self.assertEqual(services.lien(d, self.ali, '')['etat'], 'recue')
        services.refuser(d, self.ali, '')
        self.assertEqual(services.lien(d, self.awa, '')['etat'], 'envoyee')
        self.assertEqual(services.etat(self.awa, '')['texte'], '')
        self.assertEqual(services.demander(d, self.ali), 'amis')               # il change d'avis
        with self.assertRaises(Refus):                                         # déjà amis ailleurs
            services.demander(discussion(self.awa, self.ali), self.awa)
        rejoindre_file(self.awa, '')
        self.assertIsNone(rejoindre_file(self.ali, '')[0])                     # plus proposés comme inconnus

    def test_trop_tard(self):
        d = discussion(self.awa, self.ali, 'terminee', timedelta(hours=25))
        with self.assertRaises(Refus):
            services.demander(d, self.awa)
        self.assertEqual(services.derniers_inconnus(self.awa, ''), [])

    def test_trois_amis_gratuits(self):
        for i in range(3):
            amis(self.awa, personne(f'x{i}'))
        d = discussion(self.awa, self.vip)
        with self.assertRaises(Refus) as r:
            services.demander(d, self.awa)
        self.assertTrue(r.exception.premium)
        services.demander(d, self.vip)
        with self.assertRaises(Refus) as r:
            services.accepter(d, self.awa)
        self.assertTrue(r.exception.premium)
        for i in range(4):                                                     # Premium : sans limite
            amis(self.vip, personne(f'y{i}'))

    def test_non_lus_et_ordre(self):
        d, d2 = amis(self.awa, self.ali), amis(self.awa, self.vip)
        for texte in ('un', 'deux'):
            Message.objects.create(discussion=d, auteur_user=self.ali, contenu=texte)
        self.assertEqual(services.non_lus(self.awa), {d.pk: 2})
        self.assertEqual(services.non_lus(self.ali), {})
        self.assertEqual([x['id'] for x in services.mes_amis(self.awa)], [d.pk, d2.pk])
        self.assertIn('a accepté', services.etat(self.awa, '')['texte'])
        services.reponse_vue(self.awa)
        self.assertIn('2 nouveaux', services.etat(self.awa, '')['texte'])
        self.assertContains(self.page(self.awa), 'deux')
        self.assertContains(self.page(self.awa, f'/chat/{d.pk}/'), 'PSEUDO-ali')
        self.assertEqual(services.non_lus(self.awa), {})

    def test_vieux_messages(self):
        d = amis(self.awa, self.ali)
        Message.objects.bulk_create(Message(discussion=d, auteur_user=self.ali, contenu=f'n°{i}.') for i in range(210))
        r = self.page(self.awa, f'/chat/{d.pk}/')
        self.assertContains(r, 'plus anciens')
        self.assertNotContains(r, 'n°1.')
        self.assertContains(r, 'n°209.')
        self.assertContains(self.page(self.awa, f'/chat/{d.pk}/?tout=1'), 'n°1.')

    def test_retirer_bloquer_signaler(self):
        d = amis(self.awa, self.ali)
        self.client.force_login(self.vip)
        self.assertEqual(self.client.post(f'/amis/{d.pk}/retirer/').status_code, 404)
        self.client.force_login(self.awa)
        self.assertRedirects(self.client.post(f'/amis/{d.pk}/retirer/'), '/amis/')
        self.assertFalse(Blocage.objects.exists())
        self.assertEqual((services.mes_amis(self.ali), services.derniers_inconnus(self.ali, '')), ([], []))
        with self.assertRaises(Refus):
            services.demander(d, self.ali)
        d = amis(self.awa, self.ali)                                           # se retrouvent plus tard
        self.client.post(f'/amis/{d.pk}/retirer/', {'bloquer': '1'})
        self.assertEqual(Blocage.objects.get().bloque_user, self.ali)
        d = amis(self.awa, self.vip)
        self.client.post(f'/moderation/signaler/{d.pk}/', {'motif': 'insultes'})
        self.assertEqual(services.mes_amis(self.vip), [])

    def test_les_amis_suivent_le_vrai_compte(self):
        d = amis(self.awa, self.ali)
        vrai = personne('vrai')
        fusionner(self.awa, vrai)
        self.assertEqual([x['id'] for x in services.mes_amis(vrai)], [d.pk])
        self.assertEqual(Amitie.objects.get().demandeur, vrai)


class TempsReelTests(TransactionTestCase):
    def test_lu_seulement_si_on_regarde(self):
        awa, ali = personne('awa'), personne('ali')
        d = amis(awa, ali)

        async def scenario():
            a, b = (WebsocketCommunicator(ChatConsumer.as_asgi(), '/') for _ in range(2))

            async def jusqu_a(c, genre):
                while True:
                    m = await c.receive_json_from(timeout=5)
                    if m['type'] == genre:
                        return m

            for c, user in ((a, awa), (b, ali)):
                c.scope.update(url_route={'kwargs': {'discussion_id': d.id}}, session={}, user=user)
                self.assertTrue((await c.connect())[0])
            while (await jusqu_a(b, 'presence'))['user_id'] != awa.pk:          # il sait qu'elle est là
                pass
            await b.send_json_to({'action': 'regarde', 'oui': False})
            await a.send_json_to({'action': 'message', 'contenu': 'un', 'cle': 'k1'})
            await jusqu_a(b, 'message')
            lus = [await non_lus(ali)]
            await b.send_json_to({'action': 'regarde', 'oui': True})
            await a.send_json_to({'action': 'message', 'contenu': 'deux', 'cle': 'k2'})
            await jusqu_a(b, 'message')
            lus.append(await non_lus(ali))
            self.assertEqual(lus, [{d.pk: 1}, {}])
            await Utilisateur.objects.filter(pk=awa.pk).aupdate(is_suspended=True)
            await a.send_json_to({'action': 'message', 'contenu': 'trois', 'cle': 'k3'})
            self.assertIn('bloqué', (await jusqu_a(a, 'jeu_refus'))['message'])
            for c in (a, b):
                await c.disconnect()

        from channels.db import database_sync_to_async
        non_lus = database_sync_to_async(services.non_lus)
        async_to_sync(scenario)()
        from chat import presence
        self.assertFalse(presence._ouvertes or presence._regardees)               # rien ne reste en mémoire
