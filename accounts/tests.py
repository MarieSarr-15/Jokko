from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from chat.models import Discussion, Message
from games import services
from games.models import Jeu
from matching.models import FileAttente

from .models import Utilisateur
from .pseudos import nouveau_pseudo

MDP = 'Pirogue-2026'


class CompteTests(TestCase):
    def inscrire(self, email='a@example.com', mdp=MDP, client=None, **extra):
        return (client or self.client).post(
            reverse('accounts:inscription'), {'email': email, 'password': mdp}, **extra)

    def test_inscription_donne_un_pseudo_anonyme(self):
        r = self.inscrire(headers={'X-Requested-With': 'fetch'})
        u = Utilisateur.objects.get(email='a@example.com')
        self.assertRegex(u.pseudonyme, r'^[A-Z]\d{2,}$')
        self.assertEqual(r.json()['pseudo'], u.pseudonyme)
        self.assertContains(self.client.get('/'), u.pseudonyme)

    def test_refus(self):
        self.inscrire()
        for email, mdp in (('A@example.com', MDP), ('b@example.com', '123'), ('', MDP), ('pasunmail', MDP)):
            r = self.inscrire(email, mdp, self.client_class(), headers={'X-Requested-With': 'fetch'})
            self.assertEqual((r.status_code, bool(r.json()['erreurs'])), (400, True))
        self.assertEqual(Utilisateur.objects.count(), 1)

    def test_connexion_par_email_et_retour(self):
        self.inscrire()
        url = reverse('accounts:connexion')
        for suite, attendu in (('/jeux/', '/jeux/'), ('https://pirate.example/', '/')):
            c = self.client_class()
            r = c.post(f'{url}?next={suite}', {'username': 'A@example.com', 'password': MDP})
            self.assertRedirects(r, attendu)
        r = self.client_class().post(url, {'username': 'a@example.com', 'password': 'faux'},
                                     headers={'X-Requested-With': 'fetch'})
        self.assertEqual(r.status_code, 400)

    def test_pseudo_s_allonge_quand_les_courts_sont_pris(self):
        Utilisateur.objects.bulk_create(
            Utilisateur(username=f'{l}{n}', pseudonyme=f'{l}{n}')
            for l in 'ABCDEFGHJKLMNPQRSTUVWXYZ' for n in range(10, 100))
        self.assertRegex(nouveau_pseudo(), r'^[A-Z]\d{3}$')

    def test_se_connecter_garde_la_discussion(self):
        call_command('charger_jeux', verbosity=0)
        self.client.get('/')
        moi = self.client.session['guest_id']
        d = Discussion.objects.create(participant1_guest='autre', participant2_guest=moi)
        Message.objects.create(discussion=d, auteur_guest=moi, contenu='salut')
        FileAttente.objects.create(session_guest_id=moi, statut='matched', discussion=d)
        ancienne = Discussion.objects.create(participant1_guest=moi, statut='terminee')
        self.inscrire()
        u = Utilisateur.objects.get()
        d.refresh_from_db()
        self.assertEqual((d.participant2_user, d.participant2_guest, d.participant1_guest), (u, '', 'autre'))
        self.assertEqual(d.messages.get().auteur_user, u)
        self.assertEqual(self.client.get(reverse('chat:salle', args=[d.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse('matching:statut')).json()['statut'], 'matched')
        services.lancer(d, u, moi, Jeu.objects.get(slug='morpion').id)
        ancienne.refresh_from_db()
        self.assertEqual(ancienne.participant1_guest, moi)

    def test_jamais_deux_fois_dans_la_meme_discussion(self):
        self.inscrire()
        u = Utilisateur.objects.get()
        c = self.client_class()
        c.get('/')
        d = Discussion.objects.create(participant1_user=u, participant2_guest=c.session['guest_id'])
        c.post(reverse('accounts:connexion'), {'username': u.email, 'password': MDP})
        d.refresh_from_db()
        self.assertIsNone(d.participant2_user)
