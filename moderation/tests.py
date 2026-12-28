from django.test import TestCase
from django.urls import reverse

from accounts.models import Utilisateur

from .models import Suggestion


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
        self.assertNotContains(chef.get(page), 'Signalés')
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
