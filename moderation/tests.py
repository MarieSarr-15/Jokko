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
        self.assertNotContains(self.client.get(page), 'idée 2')
