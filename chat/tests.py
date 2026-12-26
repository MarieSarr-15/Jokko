import tempfile
from pathlib import Path
from unittest.mock import patch

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import Utilisateur
from games.models import Jeu, Partie

from .consumers import ChatConsumer
from .models import Discussion, Message

WEBM = b'\x1aE\xdf\xa3' + b'0' * 100


class AudioTests(TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        stockage = patch.object(Message._meta.get_field('audio'), 'storage',
                                FileSystemStorage(location=self.dossier.name))
        stockage.start()
        self.addCleanup(stockage.stop)
        self.client.get('/')
        self.d = Discussion.objects.create(
            participant1_guest=self.client.session['guest_id'], participant2_guest='autre')

    def envoyer(self, contenu, client=None):
        return (client or self.client).post(
            reverse('chat:envoyer_audio', args=[self.d.id]), {'audio': SimpleUploadedFile('a', contenu)})

    def test_cycle_de_vie(self):
        self.assertEqual(self.envoyer(WEBM).status_code, 200)
        msg = Message.objects.get(type='audio')
        url = reverse('chat:ecouter_audio', args=[msg.id])
        r = self.client.get(url)
        self.assertEqual((r['Content-Type'], b''.join(r.streaming_content)), ('audio/webm', WEBM))
        r.close()
        self.assertEqual(self.client_class().get(url).status_code, 404)
        self.assertEqual(len(list(Path(self.dossier.name).iterdir())), 1)
        self.client.post(reverse('chat:suivant', args=[self.d.id]))
        self.assertEqual(list(Path(self.dossier.name).iterdir()), [])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.envoyer(WEBM).status_code, 409)

    def test_refus(self):
        self.assertEqual(self.envoyer(b'<script>').status_code, 400)
        self.assertEqual(self.envoyer(WEBM + b'0' * 2 * 1024 * 1024).status_code, 400)
        self.assertEqual(self.envoyer(WEBM, self.client_class()).status_code, 404)


class TempsReelTests(TransactionTestCase):
    def test_partie_a_deux(self):
        call_command('charger_jeux', verbosity=0, stdout=tempfile.TemporaryFile('w+', encoding='utf-8'))
        x15, b22 = (Utilisateur.objects.create_user(n, pseudonyme=n) for n in ('X15', 'B22'))
        d = Discussion.objects.create(participant1_user=x15, participant2_user=b22)
        morpion = Jeu.objects.get(slug='morpion')
        epuise = Jeu.objects.get(slug='action-verite-duo')
        for _ in range(5):  # ses 5 parties du jour sont déjà jouées
            Partie.objects.create(discussion=d, jeu=epuise, statut='terminee', lanceur_user=x15)

        def ouvrir(user):
            c = WebsocketCommunicator(ChatConsumer.as_asgi(), '/')
            c.scope.update(url_route={'kwargs': {'discussion_id': d.id}}, session={}, user=user)
            return c

        async def lire(c, genre):
            while True:
                m = await c.receive_json_from(timeout=5)
                if m['type'] == genre:
                    return m

        async def scenario():
            intrus = ouvrir(None)
            self.assertFalse((await intrus.connect())[0])
            a, b = ouvrir(x15), ouvrir(b22)
            for c in (a, b):
                self.assertTrue((await c.connect())[0])
            await a.send_json_to({'action': 'invite_jeu', 'jeu_id': epuise.id})
            self.assertTrue((await lire(a, 'jeu_refus'))['premium'])
            await Partie.objects.all().adelete()               # le lendemain
            await a.send_json_to({'action': 'invite_jeu', 'jeu_id': morpion.id})
            vue = (await lire(b, 'jeu'))['vue']
            self.assertFalse(vue['lanceur'])
            self.assertTrue((await lire(a, 'jeu'))['vue']['lanceur'])
            await b.send_json_to({'action': 'repondre_jeu', 'partie_id': vue['id'], 'accepter': True})
            va, vb = (await lire(a, 'jeu'))['vue'], (await lire(b, 'jeu'))['vue']
            self.assertEqual({va['etat']['phase'], vb['etat']['phase']}, {'annonce'})
            for c in (a, b):  # tous les deux ont lu l'annonce
                await c.send_json_to({'action': 'coup', 'partie_id': vue['id'], 'coup': {'type': 'pret'}})
                va, vb = (await lire(a, 'jeu'))['vue'], (await lire(b, 'jeu'))['vue']
            self.assertNotEqual(va['etat']['mon_tour'], vb['etat']['mon_tour'])
            c = a if va['etat']['mon_tour'] else b
            await c.send_json_to({'action': 'coup', 'partie_id': vue['id'], 'coup': {'case': 7}})
            va, vb = (await lire(a, 'jeu'))['vue'], (await lire(b, 'jeu'))['vue']
            signes = {va['etat']['dernier']['signe'], vb['etat']['dernier']['signe']}
            self.assertEqual(len(signes), 1)
            self.assertEqual({va['etat']['dernier']['moi'], vb['etat']['dernier']['moi']}, {True, False})
            for c in (a, b):
                await c.disconnect()

        async_to_sync(scenario)()
