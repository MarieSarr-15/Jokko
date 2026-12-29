import hashlib
import hmac
import json
import time
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Utilisateur
from subscriptions.models import Abonnement

from . import manuel, saspay
from .models import Paiement
from .services import PaiementService, numero_wave

WAVE = 'https://wave.example/payer'


@override_settings(SASPAY_SECRET_KEY='sk_test_x', SASPAY_WEBHOOK_SECRET='secret', DEBUG=True, PAIEMENT_MANUEL=False)
class PaiementTests(TestCase):
    """Aucun vrai appel : saspay._appeler est toujours remplacé."""

    def setUp(self):
        cache.clear()
        self.user = Utilisateur.objects.create_user(
            'a', email='a@example.com', password='x', pseudonyme='X15')
        self.client.force_login(self.user)
        self.id = str(uuid.uuid4())
        self.etat = {'id': self.id, 'status': 'PENDING', 'requested_amount': '600.00', 'currency': 'XOF'}
        self.envois = []
        self.erreurs = []
        p = patch.object(saspay, '_appeler', side_effect=self.faux_saspay)
        self.api = p.start()
        self.addCleanup(p.stop)

    def faux_saspay(self, methode, chemin, corps=None, cle_unique=None):
        if methode == 'GET':
            return self.etat
        self.envois.append((dict(corps), cle_unique))
        if self.erreurs:
            raise self.erreurs.pop(0)
        return {'id': self.id, 'status': 'PENDING', 'checkout_url': WAVE}

    def payer(self, tel='77 123 45 67'):
        return self.client.post('/paiements/initier/', {'telephone': tel})

    def premium(self):
        return Utilisateur.objects.get(pk=self.user.pk).est_premium

    def webhook(self, secret='secret', decalage=0, corps=None):
        corps = corps or json.dumps({'event': 'transaction.success', 'data': {'id': self.id}})
        t = str(int(time.time()) + decalage)
        sig = hmac.new(secret.encode(), f'{t}.{corps}'.encode(), hashlib.sha256).hexdigest()
        return self.client.post('/paiements/webhook/saspay/', corps, content_type='application/json',
                                headers={'X-Webhook-Signature': sig, 'X-Webhook-Timestamp': t})

    def test_numero(self):
        for bon in ('771234567', '77 123 45 67', '+221 77 123 45 67', '00221771234567', '221-77-123-45-67'):
            self.assertEqual(numero_wave(bon), '+221771234567')
        for faux in ('', None, '338001122', '77123456', '7712345678', '+33612345678', '７７1234567'):
            self.assertIsNone(numero_wave(faux))

    def test_parcours_complet(self):
        r = self.payer()
        self.assertRedirects(r, WAVE, fetch_redirect_response=False)
        corps, cle = self.envois[0]
        p = Paiement.objects.get()
        self.assertEqual((corps['amount'], corps['network'], corps['customer']['phone'], cle),
                         ('600.00', 'wave_sn', '+221771234567', p.reference))
        self.assertEqual(corps['fee_charge_mode'], 'DEDUCTED')
        self.assertNotIn('771234567', json.dumps(p.metadata))
        url = f'/paiements/retour/{p.reference}/'
        self.assertContains(self.client.get(url), 'On attend Wave')
        self.assertFalse(self.premium())
        self.etat['status'] = 'SUCCESS'
        self.assertRedirects(self.client.get(url), '/compte/profil/', fetch_redirect_response=False)
        self.assertTrue(self.premium())
        self.client.get(url)
        self.webhook()
        self.assertEqual(Abonnement.objects.count(), 1)

    def test_echec_montant_devise_statut_inconnu(self):
        self.payer()
        p = Paiement.objects.get()
        for faux in ({'requested_amount': '5.00'}, {'currency': 'NGN'}, {'requested_amount': None},
                     {'requested_amount': 'NaN'}, {'status': 'AUTRE'}):
            with self.subTest(faux), patch.dict(self.etat, {'status': 'SUCCESS', **faux}):
                self.client.get(f'/paiements/retour/{p.reference}/')
                self.assertFalse(self.premium())
        self.etat['status'] = 'FAILED'
        self.client.get(f'/paiements/retour/{p.reference}/')
        p.refresh_from_db()
        self.assertEqual(p.statut, 'echoue')

    def test_paye_sans_revenir(self):
        self.payer()
        self.etat['status'] = 'SUCCESS'
        self.client.get('/premium/')
        self.assertTrue(self.premium())

    def test_pas_de_deuxieme_paiement_si_deja_paye(self):
        self.payer()
        self.etat['status'] = 'SUCCESS'
        self.payer()
        self.assertEqual(Paiement.objects.count(), 1)

    def test_webhook(self):
        self.payer()
        self.assertEqual(self.webhook().status_code, 200)
        self.assertFalse(self.premium())  # le message seul ne suffit pas
        self.etat['status'] = 'SUCCESS'
        self.assertEqual(self.webhook(secret='faux').status_code, 403)
        self.assertEqual(self.webhook(decalage=-600).status_code, 403)
        self.assertEqual(self.webhook(corps='[]').status_code, 400)
        self.assertFalse(self.premium())
        self.assertEqual(self.webhook().status_code, 200)
        self.assertTrue(self.premium())
        with override_settings(SASPAY_WEBHOOK_SECRET=''):
            self.assertEqual(self.webhook(secret='').status_code, 503)

    def test_jours_restants_gardes(self):
        fin = timezone.now() + timedelta(days=10)
        Abonnement.objects.create(utilisateur=self.user, date_debut=timezone.now(), date_fin=fin)
        p = PaiementService.confirmer(Paiement.objects.create(utilisateur=self.user))
        self.assertEqual(p.abonnement.date_fin, fin + timedelta(days=30))
        self.assertEqual(Abonnement.objects.filter(est_actif=True).count(), 1)

    def test_coupure_meme_cle(self):
        self.erreurs = [saspay.SaspayErreur('TimeoutError')]
        self.assertRedirects(self.payer(), WAVE, fetch_redirect_response=False)
        self.assertEqual(self.envois[0][1], self.envois[1][1])

    def test_adresse_locale_refusee(self):
        self.erreurs = [saspay.SaspayErreur('{"return_url": "invalide"}', 422)]
        self.assertRedirects(self.payer(), WAVE, fetch_redirect_response=False)
        self.assertNotIn('return_url', self.envois[1][0])
        self.assertNotEqual(self.envois[0][1], self.envois[1][1])

    def test_refus(self):
        self.erreurs = [saspay.SaspayErreur('non', 403)]
        self.assertRedirects(self.payer(), '/premium/')
        self.assertEqual(Paiement.objects.get().statut, 'echoue')
        self.payer(tel='123')
        self.assertEqual(Paiement.objects.count(), 1)
        for _ in range(8):
            self.payer()
        self.assertEqual(Paiement.objects.count(), 5)

    def test_acces(self):
        self.assertEqual(self.client.get('/paiements/initier/').status_code, 405)
        self.payer()
        ref = Paiement.objects.get().reference
        autre = Utilisateur.objects.create_user('b', email='b@example.com', pseudonyme='B2')
        self.client.force_login(autre)
        self.assertEqual(self.client.get(f'/paiements/retour/{ref}/').status_code, 404)
        self.client.logout()
        self.assertEqual(self.payer().status_code, 302)
        self.assertEqual(Paiement.objects.count(), 1)
        for ancien in ('webhook/wave/', 'webhook/orange/', f'confirmer/{ref}/'):
            self.assertEqual(self.client.post(f'/paiements/{ancien}').status_code, 404)

    def test_cle_absente_ou_test_en_ligne(self):
        for conf in ({'SASPAY_SECRET_KEY': ''}, {'DEBUG': False}):
            with self.subTest(conf), override_settings(**conf):
                self.assertContains(self.client.get('/premium/'), 'pas encore disponible')
                self.payer()
        self.assertEqual(self.envois, [])
        self.assertContains(self.client.get('/premium/'), 'Payer 600 FCFA avec Wave')


@override_settings(PAIEMENT_MANUEL=True)
class PaiementManuelTests(TestCase):

    def setUp(self):
        cache.clear()
        self.user = Utilisateur.objects.create_user('a', email='a@example.com', pseudonyme='X15')
        self.chef = Utilisateur.objects.create_superuser('c', email='c@example.com', pseudonyme='C1')
        self.client.force_login(self.user)

    def declarer(self, tel='77 123 45 67', **plus):
        return self.client.post('/paiements/declarer/', {'telephone': tel, **plus})

    def decider(self, choix, ref=None):
        ref = ref or Paiement.objects.latest('cree_le').reference
        return self.client.post(f'/paiements/decider/{ref}/', {'choix': choix})

    def premium(self):
        return Utilisateur.objects.get(pk=self.user.pk).est_premium

    def etat(self):
        return self.client.get('/paiements/etat/').json()['statut']

    def test_parcours(self):
        r = self.client.get('/premium/')
        self.assertContains(r, 'Payer 600 FCFA avec Wave')
        self.assertNotContains(r, 'J’ai payé')
        self.assertRedirects(self.declarer(), manuel.lien_wave(600), fetch_redirect_response=False)
        r = self.client.get('/premium/')
        self.assertContains(r, 'J’ai payé')
        self.assertNotContains(r, 'Patiente, ton abonnement')
        self.client.post('/paiements/jai-paye/')
        r = self.client.get('/premium/')
        self.assertContains(r, 'Patiente, ton abonnement')
        self.assertFalse(self.premium())
        self.assertRedirects(self.declarer('78 000 00 00', corriger='1'), '/premium/')
        p = Paiement.objects.get()
        self.assertEqual((p.montant, p.metadata['telephone'], p.metadata['dit_paye']),
                         (600, '+221780000000', True))
        self.assertEqual(self.etat(), 'en_attente')
        self.client.force_login(self.chef)
        self.assertContains(self.client.get('/compte/profil/'), 'Tableau de bord')
        r = self.client.get('/paiements/tableau-de-bord/')
        self.assertContains(r, '+221780000000')
        self.assertContains(r, 'dit avoir payé')
        self.assertEqual((r.context['recu'], r.context['nb_abonnes'], r.context['membres']), (0, 0, 1))
        for choix in ('accepter', 'accepter', 'refuser'):
            self.decider(choix)
        self.assertTrue(self.premium())
        self.assertEqual(Abonnement.objects.count(), 1)
        r = self.client.get('/paiements/tableau-de-bord/?partiel=1')
        self.assertContains(r, 'Rien à valider')
        self.assertNotContains(r, '<html')
        self.assertEqual((r.context['recu'], r.context['nb_abonnes']), (600, 1))
        self.client.force_login(self.user)
        self.assertEqual(self.etat(), 'confirme')
        self.assertContains(self.client.get('/premium/'), 'Premium actif')

    def test_offre_24_heures(self):
        r = self.declarer(offre='jour')
        self.assertRedirects(r, manuel.lien_wave(100), fetch_redirect_response=False)
        self.assertIn('amount=100', r.url)
        self.assertContains(self.client.get('/premium/'), 'Tu as payé 100 FCFA (1 jour)')
        self.declarer(offre='mois', corriger='1')                 # change d'avis avant de payer
        self.assertEqual(Paiement.objects.get().montant, 600)
        self.declarer(offre='jour', corriger='1')
        self.declarer(offre='pirate', corriger='1')
        self.client.post('/paiements/jai-paye/')
        self.declarer(offre='mois', corriger='1')                 # trop tard : il a déjà payé 100
        self.assertEqual(Paiement.objects.get().montant, 100)
        self.client.force_login(self.chef)
        self.assertContains(self.client.get('/paiements/tableau-de-bord/'), '100 FCFA — 1 jour')
        self.decider('accepter')
        abo = Abonnement.objects.get()
        self.assertAlmostEqual(abo.date_fin, timezone.now() + timedelta(hours=24), delta=timedelta(minutes=1))
        self.assertTrue(self.premium())
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get('/jeux/'), 'Ton Premium est terminé')
        Abonnement.objects.update(date_fin=timezone.now() - timedelta(minutes=1))
        self.assertFalse(self.premium())
        self.assertContains(self.client.get('/jeux/'), 'Ton Premium est terminé')
        self.assertContains(self.client.get('/premium/'), 'Choisis ton offre')
        Abonnement.objects.update(date_fin=timezone.now() - timedelta(days=2))
        self.assertNotContains(self.client.get('/jeux/'), 'Ton Premium est terminé')

    def test_offre_semaine(self):
        r = self.client.get('/premium/')
        for texte in ('100 FCFA', '300 FCFA', '600 FCFA', '1 semaine'):
            self.assertContains(r, texte)
        self.assertIn('amount=300', self.declarer(offre='semaine').url)
        self.client.force_login(self.chef)
        self.decider('accepter')
        abo = Abonnement.objects.get()
        self.assertEqual(abo.montant, 300)
        self.assertAlmostEqual(abo.date_fin, timezone.now() + timedelta(days=7), delta=timedelta(minutes=1))

    def test_refus_puis_nouvelle_demande(self):
        self.declarer()
        self.client.force_login(self.chef)
        self.assertContains(self.client.get('/paiements/tableau-de-bord/'), 'a ouvert Wave')
        self.decider('refuser')
        self.decider('accepter')
        self.assertFalse(self.premium())
        self.client.force_login(self.user)
        r = self.client.get('/premium/')
        self.assertContains(r, 'pas trouvé ton paiement')
        self.assertNotContains(r, 'J’ai payé')
        self.declarer()
        self.assertContains(self.client.get('/premium/'), 'J’ai payé')

    def test_reserve_admin(self):
        self.declarer()
        for url in ('/paiements/tableau-de-bord/', '/paiements/tableau-de-bord/?partiel=1'):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get('/compte/profil/'), 'Tableau de bord')
        self.assertEqual(self.decider('accepter').status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get('/paiements/tableau-de-bord/').status_code, 302)
        self.assertEqual(self.decider('accepter').status_code, 302)
        self.client.force_login(self.chef)
        ref = Paiement.objects.get().reference
        self.assertEqual(self.client.get(f'/paiements/decider/{ref}/').status_code, 405)
        self.assertEqual(self.decider('autre').status_code, 400)
        self.assertFalse(self.premium())

    def test_numero_faux_et_fetch(self):
        self.assertRedirects(self.declarer('123'), '/premium/')
        def envoi(tel):
            return self.client.post('/paiements/declarer/', {'telephone': tel},
                                    headers={'X-Requested-With': 'fetch'}).status_code
        self.assertEqual(envoi('123'), 400)
        self.client.post('/paiements/jai-paye/')
        self.assertEqual(Paiement.objects.count(), 0)
        self.assertEqual(envoi('771234567'), 204)
        self.assertEqual(Paiement.objects.count(), 1)

    def test_cases_du_tableau(self):
        self.declarer()
        self.client.force_login(self.chef)
        url = '/paiements/tableau-de-bord/?vue='
        self.assertContains(self.client.get(url + 'membres'), 'inscrit le')
        self.assertContains(self.client.get(url + 'abonnes'), 'Aucun abonné')
        self.assertContains(self.client.get(url + 'nimporte'), '+221771234567')
        self.decider('accepter')
        self.assertContains(self.client.get(url + 'membres'), 'X15 ⭐')
        self.assertNotContains(self.client.get(url + 'membres'), 'a@example.com')
        for vue in ('abonnes', 'paiements'):
            r = self.client.get(f'{url}{vue}&partiel=1')
            self.assertContains(r, 'X15')
            self.assertNotContains(r, '<html')

    def test_admin_sans_abonnement(self):
        self.client.force_login(self.chef)
        Abonnement.objects.create(utilisateur=self.chef, date_debut=timezone.now(),
                                  date_fin=timezone.now() + timedelta(days=30))
        self.assertRedirects(self.client.get('/premium/'), '/paiements/tableau-de-bord/')
        r = self.client.get('/compte/profil/')
        self.assertContains(r, 'Compte admin')
        for mot in ('Premium', '⭐', '🔒', 'jusqu’au'):
            self.assertNotContains(r, mot)
        self.assertNotContains(self.client.get('/jeux/'), 'jk-cadenas')
        self.assertNotContains(self.client.get('/'), 'Premium')
        self.declarer()
        self.assertEqual(Paiement.objects.count(), 0)
        self.assertEqual(self.client.get('/paiements/tableau-de-bord/').context['nb_abonnes'], 0)
        self.client.logout()
        self.assertContains(self.client.get('/'), '600 FCFA')
