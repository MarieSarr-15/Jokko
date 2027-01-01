import json
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.membres import Refus
from moderation.models import Signalement
from salons.tests import personne

from . import services
from .models import MessageMystere


class MystereTests(TestCase):
    def setUp(self):
        self.awa, self.moussa, self.fatou = (personne(n) for n in ('awa', 'moussa', 'fatou'))

    def agir(self, user, m, action, **donnees):
        self.client.force_login(user)
        return self.client.post(f'/mystere/{m.pk}/{action}/', donnees)

    def test_du_message_a_la_discussion(self):
        self.client.force_login(self.awa)
        self.client.post('/mystere/envoyer/', {'contenu': 'Ton rêve ?'})
        m = MessageMystere.objects.get()
        self.assertIsNone(services.message_recu(self.awa))       # jamais chez soi
        self.assertEqual(services.etat(self.moussa)['texte'], 'Tu as un message mystère')
        self.assertIsNone(services.message_recu(self.fatou))     # une seule personne le reçoit
        self.agir(self.moussa, m, 'repondre', contenu='Voyager')
        self.assertIn('répondu', services.etat(self.awa)['texte'])
        page = self.client.get('/mystere/')
        self.assertNotContains(page, 'PSEUDO-awa')
        self.client.force_login(self.awa)
        self.assertContains(self.client.get('/mystere/'), 'Voyager')
        self.assertEqual(services.etat(self.awa)['texte'], '')   # vu
        self.assertRedirects(self.agir(self.awa, m, 'discuter'), '/mystere/')
        m.refresh_from_db()
        self.assertIsNone(m.discussion)                          # il faut les deux
        self.assertIn('veut discuter', services.etat(self.moussa)['texte'])
        r = self.agir(self.moussa, m, 'discuter')
        m.refresh_from_db()
        self.assertRedirects(r, f'/chat/{m.discussion_id}/')
        self.assertIn('ouverte', services.etat(self.awa)['texte'])
        self.assertEqual([x.contenu for x in m.discussion.messages.exclude(type='systeme')], ['Ton rêve ?', 'Voyager'])
        self.assertNotIn('PSEUDO', json.dumps(services.echanges(self.awa)))

    def test_deux_par_jour_illimite_pour_les_abonnes(self):
        for _ in range(2):
            services.envoyer(self.awa, 'x')
        with self.assertRaises(Refus) as r:
            services.envoyer(self.awa, 'x')
        self.assertTrue(r.exception.premium)
        MessageMystere.objects.update(cree_le=timezone.now() - timedelta(days=1))
        services.envoyer(self.awa, 'x')
        vip = personne('vip', abonne=True)
        for _ in range(5):
            services.envoyer(vip, 'x')

    def test_passer_et_oubli(self):
        m = services.envoyer(self.awa, 'x')
        services.message_recu(self.moussa)
        self.agir(self.moussa, m, 'passer')
        self.assertIsNone(services.message_recu(self.moussa))    # ne revient jamais
        self.assertEqual(services.message_recu(self.fatou), m)
        MessageMystere.objects.update(recu_le=timezone.now() - timedelta(hours=25))
        ali = personne('ali')
        self.assertEqual(services.message_recu(ali), m)
        self.assertIsNone(services.message_recu(self.fatou))
        self.agir(self.fatou, m, 'repondre', contenu='trop tard')
        m.refresh_from_db()
        self.assertEqual((m.statut, m.destinataire), ('recu', ali))

    def test_signaler_et_refuser(self):
        m = services.envoyer(self.awa, 'insulte')
        services.message_recu(self.moussa)
        self.agir(self.fatou, m, 'signaler')                     # pas son message
        self.assertFalse(Signalement.objects.exists())
        self.agir(self.moussa, m, 'signaler')
        s = Signalement.objects.get()
        self.assertEqual((s.signale_user, s.description), (self.awa, 'insulte'))
        self.assertIsNone(services.message_recu(self.fatou))     # retiré
        services.envoyer(self.awa, 'encore')
        self.assertIsNone(services.message_recu(self.moussa))    # ils ne se retrouvent plus
        MessageMystere.objects.exclude(pk=m.pk).delete()
        m2 = services.envoyer(self.awa, 'y')
        services.message_recu(self.fatou)
        services.repondre(self.fatou, m2.pk, 'non')
        self.agir(self.fatou, m2, 'refuser')
        self.agir(self.awa, m2, 'discuter')
        m2.refresh_from_db()
        self.assertEqual((m2.statut, m2.discussion), ('fini', None))

    def test_visiteur(self):
        self.assertNotContains(self.client.get('/mystere/'), 'attend quelqu’un')
        services.envoyer(self.awa, 'secret')
        r = self.client.get('/mystere/')
        self.assertContains(r, 'attend quelqu’un')
        self.assertNotContains(r, 'secret')
        self.assertEqual(self.client.get('/mystere/etat/').json()['texte'], '')
        # Il écrit sans mail : son téléphone reçoit un pseudo
        self.assertEqual(self.client.post('/mystere/envoyer/', {'contenu': 'x'}).status_code, 302)
        self.assertTrue(MessageMystere.objects.get(contenu='x').auteur.sans_mail)
