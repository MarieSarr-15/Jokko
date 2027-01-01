import json
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric import ec
from django.core import signing
from django.test import SimpleTestCase, TestCase

from chat import presence
from chat.consumers import ChatConsumer
from salons.tests import personne

from . import notifs, services, webpush
from .models import Appareil
from .tests import amis, discussion

FCM = 'https://fcm.googleapis.com/fcm/send/'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) Safari'


class ChiffrementTests(SimpleTestCase):
    def test_exemple_de_la_norme(self):
        """RFC 8291, annexe A."""
        prive = ec.derive_private_key(int.from_bytes(webpush.de_b64('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw'), 'big'), ec.SECP256R1())
        self.assertEqual(webpush.b64(webpush.chiffrer(
            b'When I grow up, I want to be a watermelon',
            'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4',
            'BTBZMqHH6r4Tts7J_aSIgg', webpush.de_b64('DGv6ra1nlYgDCS1FRnbzlw'), prive)),
            'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN')

    def test_seulement_les_vrais_serveurs(self):
        for bonne in (FCM + 'x', 'https://web.push.apple.com/x', 'https://updates.push.services.mozilla.com/wpush/v2/x'):
            self.assertTrue(webpush.adresse_acceptee(bonne), bonne)
        for fausse in ('http://fcm.googleapis.com/x', 'https://127.0.0.1/x', 'https://fcm.googleapis.com.pirate.sn/x',
                       'https://pirate.sn/fcm.googleapis.com', 'https://a@fcm.googleapis.com/x', 'https://fcm.googleapis.com:8000/x', '', 'https://[x'):
            self.assertFalse(webpush.adresse_acceptee(fausse), fausse)


class NotificationTests(TestCase):
    def setUp(self):
        self.awa, self.ali = personne('awa'), personne('ali')
        cle = webpush.b64(webpush._point(ec.generate_private_key(ec.SECP256R1()).public_key()))
        self.abo = {'endpoint': FCM + 'ali', 'keys': {'p256dh': cle, 'auth': webpush.b64(b'0' * 16)}}
        self.client.force_login(self.ali)
        self.envois = []
        faux = patch.object(notifs._facteurs, 'submit', lambda f, appareils, donnees: self.envois.append((appareils, donnees)))
        faux.start()
        self.addCleanup(faux.stop)

    def abonner(self, **plus):
        return self.client.post('/amis/appareil/', json.dumps({**self.abo, **plus}), 'application/json').status_code

    def test_de_la_demande_au_message(self):
        self.assertEqual(self.abonner(), 204)
        with self.captureOnCommitCallbacks(execute=True):
            d = discussion(self.awa, self.ali)
            services.demander(d, self.awa)
        self.assertEqual(self.envois[-1][1]['texte'], 'PSEUDO-awa veut t’ajouter en ami')
        with self.captureOnCommitCallbacks(execute=True):
            services.accepter(d, self.ali)
        self.assertEqual(len(self.envois), 1)                       # awa n'a rien autorisé
        c = ChatConsumer()
        c.discussion_id, c.user, c.guest_id = str(d.pk), self.awa, ''
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(2):
                c._enregistrer('mon secret', 'texte', 'k1')         # renvoyé après une coupure
        self.assertEqual(len(self.envois), 2)
        donnees = self.envois[-1][1]
        self.assertEqual((donnees['texte'], donnees['adresse']), ('PSEUDO-awa t’a écrit', f'/chat/{d.pk}/'))
        self.assertNotIn('secret', json.dumps(donnees))
        presence.regarder(d.pk, self.ali.pk)                        # il regarde déjà la discussion
        with self.captureOnCommitCallbacks(execute=True):
            c._enregistrer('encore', 'texte')
        presence.regarder(d.pk, self.ali.pk, False)
        self.assertEqual(len(self.envois), 2)

    def test_inscription_du_telephone(self):
        for fausse in ({'endpoint': 'https://pirate.sn/'}, {'endpoint': None}, {'keys': {}}, {'keys': {'p256dh': 'AA', 'auth': 'AA'}}):
            self.assertEqual(self.abonner(**fausse), 400)
        self.assertEqual(self.client_class().post('/amis/appareil/', '{}', 'application/json').status_code, 302)
        self.abonner()
        for i in range(6):
            self.abonner(endpoint=f'{FCM}{i}')
        self.assertEqual(Appareil.objects.count(), notifs.MAX_APPAREILS)
        self.client.force_login(self.awa)
        self.abonner(endpoint=f'{FCM}5')                            # même téléphone, autre compte
        self.assertEqual(Appareil.objects.get(endpoint=f'{FCM}5').utilisateur, self.awa)
        self.client.get('/compte/deconnexion/')
        self.assertFalse(Appareil.objects.filter(utilisateur=self.awa).exists())

    def test_telephone_disparu(self):
        self.abonner()
        appareils = list(Appareil.objects.values_list('pk', 'endpoint', 'p256dh', 'auth'))
        for code, restent in ((201, 1), (500, 1), (410, 0)):
            with patch.object(webpush, 'envoyer', return_value=code), patch.object(notifs, 'close_old_connections'):
                notifs._livrer(appareils, {})
            self.assertEqual(Appareil.objects.count(), restent)

    def test_proposees_avec_un_ami_seulement(self):
        self.assertNotContains(self.client.get('/amis/'), 'notifsOui')
        amis(self.awa, self.ali)
        self.assertContains(self.client.get('/amis/'), webpush.cle_publique())
        self.assertEqual(self.client.get('/sw.js')['Content-Type'], 'text/javascript')

    def test_icone_iphone_retrouve_le_compte(self):
        self.ali.sans_mail = True
        self.ali.save()
        self.assertNotContains(self.client.get('/'), '?cle=')
        page = self.client.get('/', headers={'User-Agent': IPHONE})
        cle = signing.dumps(self.ali.pk, salt='jokkoo.appli')
        self.assertContains(page, '/manifest.webmanifest?cle=')
        debut = self.client.get('/manifest.webmanifest', {'cle': cle}).json()['start_url']
        appli = self.client_class()
        self.assertRedirects(appli.get(debut), '/amis/')
        self.assertEqual(int(appli.session['_auth_user_id']), self.ali.pk)
        for fausse in ('pirate', signing.dumps(self.ali.pk, salt='autre')):
            c = self.client_class()
            c.get(f'/amis/entrer/{fausse}/')
            self.assertNotIn('_auth_user_id', c.session)
        with patch('django.core.signing.time.time', return_value=9e9):
            c = self.client_class()
            c.get(debut)
        self.assertNotIn('_auth_user_id', c.session)                # trop vieux
        c = self.client_class()
        c.get(f'/amis/entrer/{signing.dumps(self.awa.pk, salt="jokkoo.appli")}/')
        self.assertNotIn('_auth_user_id', c.session)                # un compte avec mail se connecte avec son mail
