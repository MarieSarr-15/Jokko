from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from chat.models import Discussion, Message
from games import services
from games.models import Jeu
from matching.models import FileAttente

from . import presence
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


class PresenceTests(TestCase):
    def setUp(self):
        presence._vus.clear()
        self.addCleanup(presence._vus.clear)

    def signal(self, client, lieu=''):
        r = client.post(reverse('accounts:presence'), {'lieu': lieu})
        self.assertEqual((r.status_code, r.content), (204, b''))   # le visiteur ne voit aucun nombre

    def test_membres_et_inconnus(self):
        self.signal(self.client)                                   # pas de cookie : pas une vraie page
        self.assertEqual(presence.compter()['total'], 0)
        inconnus = [self.client_class() for _ in range(3)]
        for c, lieu in zip(inconnus, ('discussion', 'jeu', 'nimporte')):
            c.get('/')
            self.signal(c, lieu)
            self.signal(c, lieu)                                   # la même personne compte une fois
        self.assertEqual(presence.compter(), {
            'total': 3, 'membres': 0, 'inconnus': 3, 'discussion': 1, 'recherche': 0, 'jeu': 1, 'salon': 0})
        inconnus[0].force_login(Utilisateur.objects.create_user('m', pseudonyme='M1'))
        self.signal(inconnus[0], 'recherche')                      # il se connecte : toujours une personne
        v = presence.compter()
        self.assertEqual((v['total'], v['membres'], v['inconnus'], v['recherche']), (3, 1, 2, 1))

    def test_disparait_apres_son_depart(self):
        presence.signaler(None, 'a', '', maintenant=1000)
        presence.signaler(None, 'b', '', maintenant=1060)
        self.assertEqual(presence.compter(maintenant=1080)['total'], 2)
        self.assertEqual(presence.compter(maintenant=1100)['total'], 1)
        self.assertEqual(presence.compter(maintenant=1200)['total'], 0)

    def test_seul_l_admin_voit_le_nombre(self):
        url = reverse('payments:tableau') + '?vue=en_ligne'
        inconnu = self.client_class()
        inconnu.get('/')
        self.signal(inconnu, 'discussion')
        self.assertEqual(inconnu.get(url).status_code, 302)
        self.client.force_login(Utilisateur.objects.create_user('m', pseudonyme='M1'))
        for suite in ('', '&partiel=1'):
            self.assertEqual(self.client.get(url + suite).status_code, 404)
        self.assertNotContains(self.client.get('/'), 'En ligne')
        self.client.force_login(Utilisateur.objects.create_superuser('c', pseudonyme='C1'))
        self.signal(self.client)                                   # l'admin ne se compte pas
        r = self.client.get(url)
        self.assertContains(r, 'Inconnus sans compte')
        self.assertEqual((r.context['en_ligne']['total'], r.context['en_ligne']['discussion']), (1, 1))
