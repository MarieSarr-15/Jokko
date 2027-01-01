from django.test import TestCase
from django.urls import reverse

from accounts.models import Utilisateur
from chat.models import Discussion, Message
from matching.services import rejoindre_file

from .models import Blocage, Signalement, Suggestion


class SuggestionTests(TestCase):
    def test_de_l_accueil_au_tableau_de_bord(self):
        envoyer = reverse('moderation:suggerer')
        self.assertContains(self.client.get('/'), envoyer)
        for texte in ('', '  ', 'x' * 501):
            self.client.post(envoyer, {'contenu': texte})
        self.assertFalse(Suggestion.objects.exists())
        for i in range(5):                                       # sans compte, 3 par jour
            self.assertRedirects(self.client.post(envoyer, {'contenu': f'idée {i} <b>'}), '/')
        self.assertEqual(Suggestion.objects.count(), 3)
        s = Suggestion.objects.first()
        lue, page = reverse('moderation:suggestion_lue', args=[s.pk]), reverse('payments:tableau') + '?vue=suggestions'
        self.client.force_login(Utilisateur.objects.create_user('m', pseudonyme='M'))
        self.assertEqual(self.client.post(lue).status_code, 404)
        self.assertEqual(self.client.get(page).status_code, 404)
        self.client.force_login(Utilisateur.objects.create_superuser('c', pseudonyme='C'))
        self.assertContains(self.client.get(page), 'idée 2 &lt;b&gt;')
        self.assertRedirects(self.client.post(lue), page)
        r = self.client.get(page)                                # lue, mais toujours dans la liste
        self.assertContains(r, 'idée 2')
        self.assertEqual((r.context['nouvelles'], r.context['suggestions'][2]), (2, s))

    def test_repondre(self):
        annonce, reponses = 'On a répondu', reverse('moderation:reponses')
        self.client.post(reverse('moderation:suggerer'), {'contenu': 'plus de jeux'})
        s = Suggestion.objects.get()
        self.assertTrue(s.utilisateur.sans_mail)
        self.assertNotContains(self.client.get('/'), annonce)
        url, chef = reverse('moderation:repondre_suggestion', args=[s.pk]), self.client_class()
        self.assertEqual(self.client.post(url, {'reponse': 'pirate'}).status_code, 404)
        chef.force_login(Utilisateur.objects.create_superuser('c', pseudonyme='C'))
        page = reverse('payments:tableau') + '?vue=suggestions'
        self.assertNotContains(chef.get(page), s.utilisateur.pseudonyme)   # reste anonyme
        chef.post(url, {'reponse': ' '})
        self.assertContains(chef.get(page), 'plus de jeux')
        self.assertRedirects(chef.post(url, {'reponse': 'Bientôt <b>'}), page)
        self.assertContains(chef.get(page), '✅ Répondu')
        autre = self.client_class()
        self.assertNotContains(autre.get('/'), annonce)
        self.assertNotContains(autre.get(reponses), 'Bientôt')
        self.assertContains(self.client.get('/jeux/'), annonce)
        self.assertContains(self.client.get(reponses), 'Bientôt &lt;b&gt;')
        self.assertNotContains(self.client.get('/'), annonce)              # vu
        chef.post(url, {'reponse': 'C’est fait !'})                        # réponse changée : il est prévenu
        self.assertContains(self.client.get('/'), annonce)


class SignalerTests(TestCase):
    def setUp(self):
        self.chef = self.client_class()
        self.chef.force_login(Utilisateur.objects.create_superuser('c', pseudonyme='C'))
        self.autre = self.client_class()
        for c in (self.client, self.autre):
            c.get('/')
        self.moi, self.lui = (c.session['guest_id'] for c in (self.client, self.autre))
        self.d = Discussion.objects.create(participant1_guest=self.moi, participant2_guest=self.lui)
        Message.objects.create(discussion=self.d, auteur_guest=self.moi, contenu='mon secret')
        Message.objects.create(discussion=self.d, auteur_guest=self.lui, contenu='vilain mot')
        self.url = reverse('moderation:signaler', args=[self.d.pk])
        self.page = reverse('payments:tableau') + '?vue=signales'

    def test_inconnus_sans_compte(self):
        self.assertContains(self.client.get(f'/chat/{self.d.pk}/'), self.url)
        self.assertEqual(self.client_class().post(self.url).status_code, 404)      # un étranger
        self.assertRedirects(self.client.post(self.url, {'motif': 'insultes'}), '/')
        self.client.post(self.url, {'motif': 'insultes'})                          # double clic
        s = Signalement.objects.get()
        self.assertEqual((s.signale_guest, s.motif, s.description), (self.lui, 'insultes', 'vilain mot'))
        self.d.refresh_from_db()
        self.assertEqual(self.d.statut, 'terminee')
        rejoindre_file(None, self.moi)
        self.assertIsNone(rejoindre_file(None, self.lui)[0])                       # plus jamais ensemble
        r = self.chef.get(self.page)
        self.assertContains(r, 'vilain mot')
        self.assertNotContains(r, 'mon secret')
        decider = reverse('moderation:decider', args=[s.pk])
        self.assertEqual(self.client.post(decider, {'choix': 'bloquer'}).status_code, 302)
        self.assertEqual(Signalement.objects.filter(statut='nouveau').count(), 1)  # seul l'admin décide
        self.assertRedirects(self.chef.post(decider, {'choix': 'bloquer'}), self.page)
        self.assertRedirects(self.autre.get('/matching/chercher/'), '/')
        self.autre.post('/compte/pseudo/')                                         # le blocage suit le compte
        self.assertTrue(Utilisateur.objects.get(sans_mail=True).is_suspended)
        self.assertContains(self.chef.get(self.page), 'Inconnu sans compte, bloqué')

    def test_debloquer(self):
        self.client.post(self.url)
        self.assertEqual(Signalement.objects.get().motif, 'autre')
        self.chef.post(reverse('moderation:decider', args=[Signalement.objects.get().pk]), {'choix': 'bloquer'})
        b = Blocage.objects.get(bloqueur_guest='', bloqueur_user=None)
        self.chef.post(reverse('moderation:debloquer_sans_compte', args=[b.pk]))
        self.assertEqual(self.autre.get('/matching/chercher/').status_code, 200)

    def test_le_signalement_suit_le_nouveau_compte(self):
        self.client.post(self.url)
        self.autre.post('/compte/pseudo/')
        lui = Utilisateur.objects.get(sans_mail=True)
        self.assertEqual(Signalement.objects.get().signale_user, lui)
        self.assertEqual(Blocage.objects.get().bloque_user, lui)
        self.chef.post(reverse('moderation:decider', args=[Signalement.objects.get().pk]), {'choix': 'bloquer'})
        self.assertRedirects(self.autre.get('/matching/chercher/'), '/')
