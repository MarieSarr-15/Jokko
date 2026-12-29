import json
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Utilisateur
from chat.models import Discussion
from subscriptions.models import Abonnement

from . import annonces, contenu, mots_meles, moteur, pierre_feuille, services
from .models import Jeu, Partie, PartieSolo, QuestionJeu


def items(n=10, bonne=0):
    return [{'texte': f'Q{i}', 'options': ['a', 'b', 'c'], 'bonne': bonne} for i in range(n)]


class ContenuTests(TestCase):
    def test_nombre_et_validite(self):
        q = contenu.questions()
        for slug, n in (('quiz-solo', 600), ('quiz-duo', 600), ('vrai-ou-faux-solo', 600),
                        ('vrai-ou-faux-duo', 600), ('action-verite-duo', 300), ('tu-preferes-duo', 300)):
            self.assertEqual(len(q[slug]), n, slug)
            self.assertEqual(len({contenu.cle(x) for x in q[slug]}), n, slug)
            if n == 600:
                self.assertEqual(len({x['explication'] for x in q[slug]}), n, slug)
        for x in q['quiz-solo'] + q['quiz-duo']:
            self.assertEqual(len(set(x['options'])), 4, x)
            self.assertIn(x['bonne_reponse'], x['options'])
        for a, b in (('quiz-solo', 'quiz-duo'), ('vrai-ou-faux-solo', 'vrai-ou-faux-duo')):
            self.assertFalse({x['explication'] for x in q[a]} & {x['explication'] for x in q[b]})
        for x in q['vrai-ou-faux-solo'] + q['vrai-ou-faux-duo']:
            self.assertEqual(x['bonne_reponse'] == 'Vrai', x['texte'] == x['explication'])


class MoteurTests(TestCase):
    def test_quiz_score_et_secret(self):
        d = moteur.nouvelle('quiz', ['1', '2'], items(1))
        t = d['debut']
        self.assertTrue(moteur.jouer(d, '1', {'type': 'repondre', 'index': 0, 'choix': 0}, t + 1))
        v = moteur.vue(d, '2', t + 1)
        self.assertTrue(v['autre_a_repondu'])
        self.assertNotIn('bonne', v)
        self.assertNotIn('autre_reponse', v)
        self.assertFalse(moteur.jouer(d, '1', {'type': 'repondre', 'index': 0, 'choix': 1}, t + 2))
        moteur.jouer(d, '2', {'type': 'repondre', 'index': 0, 'choix': 2}, t + 2)
        self.assertEqual(d['score'], {'1': 1, '2': 0})
        self.assertFalse(moteur.jouer(d, '1', {'type': 'suite', 'index': 0}, t + 2.1))
        moteur.jouer(d, '1', {'type': 'suite', 'index': 0}, t + 6)
        self.assertEqual(moteur.vue(d, '1')['resultat'], 'gagne')
        self.assertEqual(moteur.vue(d, '2')['resultat'], 'perdu')

    def test_temps(self):
        d = moteur.nouvelle('quiz', ['1', '2'], items(2))
        t = d['debut']
        self.assertFalse(moteur.jouer(d, '1', {'type': 'temps', 'index': 0}, t + 5))
        self.assertTrue(moteur.jouer(d, '1', {'type': 'temps', 'index': 0}, t + 15.2))
        self.assertEqual(d['phase'], 'correction')
        d = moteur.nouvelle('quiz', ['1'], items(2))
        moteur.jouer(d, '1', {'type': 'repondre', 'index': 0, 'choix': 0}, d['debut'] + 30)
        self.assertEqual(d['score']['1'], 0)

    def test_calcul_bonus_au_plus_rapide(self):
        d = moteur.nouvelle('calcul', ['1', '2'], items(1))
        for role, delai in (('1', 2), ('2', 1)):
            moteur.jouer(d, role, {'type': 'repondre', 'index': 0, 'choix': 0}, d['debut'] + delai)
        self.assertEqual(d['score'], {'1': 1, '2': 2})
        for _ in range(100):
            for i in moteur.generer_calculs():
                self.assertEqual(len(set(i['options'])), 3)
                self.assertTrue(i['explication'].endswith(' ' + i['options'][i['bonne']]))

    def test_compatibilite(self):
        d = moteur.nouvelle('compat', ['1', '2'], [{'texte': 'x', 'options': ['a', 'b']}] * 2)
        for i, (a, b) in enumerate(((0, 0), (0, 1))):
            moteur.jouer(d, '1', {'type': 'repondre', 'index': i, 'choix': a})
            moteur.jouer(d, '2', {'type': 'repondre', 'index': i, 'choix': b})
            moteur.jouer(d, '2', {'type': 'suite', 'index': i}, d['debut'] + 5)
        self.assertEqual(moteur.vue(d, '1')['pourcentage'], 50)

    def test_morpion_cache(self):
        d = moteur.nouvelle('morpion', ['1', '2'], premier='1')
        t, sous = d['debut'], d['dessous']
        self.assertEqual([sous.count(s) for s in ('x', 'o', '')], [16, 20, 28])
        v = moteur.vue(d, '1', t)
        self.assertEqual((set(v['grille']), v['restant'], v['restant_partie']), ({''}, 3, 90))
        self.assertFalse({'dessous', 'trouvees'} & set(v))
        croix = [i for i, s in enumerate(sous) if s == 'x']
        rond = sous.index('o')
        self.assertFalse(moteur.jouer(d, '2', {'case': croix[0]}, t + 1))
        self.assertTrue(moteur.jouer(d, '1', {'case': croix[0]}, t + 1))   # trouvé : il rejoue
        self.assertFalse(moteur.jouer(d, '1', {'case': croix[0]}, t + 1))
        self.assertTrue(moteur.jouer(d, '1', {'case': rond}, t + 2))       # raté : à l'autre
        self.assertEqual((moteur.vue(d, '2', t)['grille'][rond], d['tour']), ('', '2'))
        self.assertFalse(moteur.jouer(d, '1', {'type': 'temps', 'numero': d['numero']}, t + 4))
        self.assertFalse(moteur.jouer(d, '1', {'type': 'temps', 'numero': 0}, t + 8))
        self.assertFalse(moteur.jouer(d, '2', {'case': croix[1]}, t + 9))  # trop tard
        self.assertTrue(moteur.jouer(d, '1', {'type': 'temps', 'numero': d['numero']}, t + 9))
        self.assertEqual(d['tour'], '1')
        self.assertTrue(moteur.jouer(d, '2', {'type': 'temps', 'numero': 0}, t + 120))
        self.assertEqual([moteur.vue(d, r)['resultat'] for r in '12'], ['gagne', 'perdu'])

    def test_morpion_finit_quand_tout_est_trouve(self):
        d = moteur.nouvelle('morpion', ['1', '2'], premier='2')
        for i in [i for i, s in enumerate(d['dessous']) if s == 'x']:
            self.assertTrue(moteur.jouer(d, '2', {'case': i}, d['debut'] + 1))
        self.assertEqual((d['phase'], d['score']), ('fini', {'1': 0, '2': 16}))

    def test_pierre_feuille_partie(self):
        self.assertEqual(len(set(pierre_feuille.LEURRES)), len(pierre_feuille.LEURRES))
        d = moteur.nouvelle('pfc', ['1', '2'])

        def toucher(role, signe, delai=1):
            return moteur.jouer(d, role, {'type': 'toucher', 'numero': d['numero'], 'case': d['grille'].index(signe)}, d['debut'] + delai)

        def temps(delai, numero=None):
            return moteur.jouer(d, '1', {'type': 'temps', 'numero': numero or d['numero']}, d['debut'] + delai)

        v = moteur.vue(d, '1', d['debut'])
        self.assertEqual((len(v['grille']), len(set(v['grille'])), v['restant']), (30, 30, 5))
        faux = next(x for x in d['grille'] if x not in pierre_feuille.CIBLES)
        self.assertTrue(toucher('1', faux))                   # une erreur ne bloque pas
        self.assertFalse(toucher('1', faux))
        self.assertTrue(toucher('2', 'pierre'))
        for signe in pierre_feuille.CIBLES:
            self.assertEqual(d['phase'], 'choix')
            self.assertTrue(toucher('1', signe))
        self.assertEqual((d['phase'], d['score']), ('resultat', {'1': 1, '2': 0}))   # les 3 en premier
        v = moteur.vue(d, '2')
        self.assertEqual((v['gagnant'], v['trouves'], v['autre_trouves']), ('autre', ['pierre'], 3))
        self.assertFalse(temps(1))                            # le résultat reste affiché
        avant = d['grille']
        self.assertTrue(temps(3))
        self.assertNotEqual(avant, d['grille'])
        self.assertFalse(temps(9, numero=1))                  # message en retard
        toucher('1', 'pierre')
        toucher('2', 'feuille')
        self.assertFalse(toucher('1', 'ciseaux', 7))          # trop tard
        self.assertFalse(temps(4))
        self.assertTrue(temps(5))                             # autant chacun : égalité
        self.assertEqual((d['gagnant'], d['score']), (None, {'1': 1, '2': 0}))
        temps(3)
        toucher('2', 'feuille')
        temps(5)                                              # personne n'a les 3 : celui qui en a le plus
        self.assertEqual(d['score'], {'1': 1, '2': 1})
        while d['score']['1'] < 5:
            temps(3)
            for signe in pierre_feuille.CIBLES:
                toucher('1', signe)
        self.assertEqual(d['phase'], 'resultat')
        temps(3)
        self.assertEqual([moteur.vue(d, r)['resultat'] for r in '12'], ['gagne', 'perdu'])

    def test_pierre_feuille_s_arrete_sans_joueurs(self):
        d = moteur.nouvelle('pfc', ['1', '2'])
        for _ in range(6):
            self.assertTrue(moteur.jouer(d, '1', {'type': 'temps', 'numero': d['numero']}, d['debut'] + 9))
        self.assertEqual((d['phase'], moteur.vue(d, '1')['resultat']), ('fini', 'egalite'))

    def test_annonce_avant_chaque_jeu(self):
        for _, nom, _, m, mode, *_ in contenu.JEUX:
            self.assertEqual(len((annonces.DUO if mode == 'duo' else annonces.SOLO)[m]), 3, nom)
        d = moteur.nouvelle('quiz', ['1', '2'], items())
        annonces.poser(d)
        v = moteur.vue(d, '1', 1004)
        self.assertEqual((v['phase'], v['pret']), ('annonce', False))
        self.assertNotIn('texte', v)
        self.assertFalse(moteur.jouer(d, '1', {'type': 'repondre', 'index': 0, 'choix': 0}, 1004))
        self.assertTrue(moteur.jouer(d, '1', {'type': 'pret'}, 1004))
        self.assertFalse(moteur.jouer(d, '1', {'type': 'pret'}, 1005))
        self.assertEqual([moteur.vue(d, r, 1005)[c] for r, c in (('1', 'pret'), ('1', 'autre_pret'), ('2', 'autre_pret'))],
                         [True, False, True])
        self.assertTrue(moteur.jouer(d, '2', {'type': 'pret'}, 1006))
        v = moteur.vue(d, '1', 1006)
        self.assertEqual((v['phase'], v['restant']), ('question', 15))   # le chrono part maintenant
        d = moteur.nouvelle('morpion', ['1', '2'])
        annonces.poser(d)
        moteur.jouer(d, '1', {'type': 'pret'}, 1001)
        for coup in ({'type': 'commencer'}, {'type': 'temps', 'numero': 0}, {'type': 'pret'}, {'case': 3}):
            self.assertFalse(moteur.jouer(d, '1', coup, 9000))   # jamais sans le clic de l'autre
        self.assertEqual(moteur.vue(d, '1')['phase'], 'annonce')
        self.assertTrue(moteur.jouer(d, '2', {'type': 'pret'}, 1010))
        self.assertEqual((d['debut'], d['debut_tour']), (1010, 1010))
        d = moteur.nouvelle('mots', ['1'], niveau='moyen')
        annonces.poser(d)
        self.assertEqual(moteur.vue(d, '1')['niveau'], 'moyen')
        self.assertTrue(moteur.jouer(d, '1', {'type': 'pret'}, 2000))
        self.assertEqual(d['debut'], 2000)

    def test_action_verite_reponse_ecrite(self):
        d = moteur.nouvelle('aov', ['1', '2'], {'action': ['A'] * 10, 'verite': ['V'] * 10}, premier='1')
        moteur.jouer(d, '1', {'type': 'choisir', 'valeur': 'verite'})
        self.assertFalse(moteur.jouer(d, '2', {'type': 'valider'}))  # pas encore de réponse
        for coup in ({'texte': '  '}, {'texte': 3}, {}):
            self.assertFalse(moteur.jouer(d, '1', {'type': 'ecrire', **coup}))
        self.assertFalse(moteur.jouer(d, '2', {'type': 'ecrire', 'texte': 'triche'}))
        self.assertTrue(moteur.jouer(d, '1', {'type': 'ecrire', 'texte': 'a' * 600}))
        self.assertEqual(len(moteur.vue(d, '2')['reponse']), 500)
        self.assertTrue(moteur.jouer(d, '2', {'type': 'valider'}))
        moteur.jouer(d, '2', {'type': 'choisir', 'valeur': 'action'})
        self.assertEqual(moteur.vue(d, '1')['reponse'], '')
        self.assertFalse(moteur.jouer(d, '1', {'type': 'valider'}))  # pareil pour une action
        moteur.jouer(d, '2', {'type': 'ecrire', 'texte': 'fait'})
        self.assertTrue(moteur.jouer(d, '1', {'type': 'valider'}))

    def test_mots_meles(self):
        for niveau, (cote, nombre, _) in mots_meles.NIVEAUX.items():
            for _ in range(20):
                d = moteur.nouvelle('mots', ['1'], niveau=niveau)
                self.assertEqual((len(d['lettres']), len(d['mots'])), (cote ** 2, nombre))
                self.assertNotIn('positions', moteur.vue(d, '1'))
                self.assertFalse(moteur.jouer(d, '1', {'type': 'trouver', 'de': 0, 'a': cote + 2}))
                for mot, (de, a) in d['positions'].items():
                    self.assertTrue(moteur.jouer(d, '1', {'type': 'trouver', 'de': a, 'a': de}), mot)
                    self.assertFalse(moteur.jouer(d, '1', {'type': 'trouver', 'de': de, 'a': a}))
                self.assertEqual((d['phase'], d['score']['1']), ('fini', nombre))
        d = moteur.nouvelle('mots', ['1'], niveau='facile')
        self.assertTrue(moteur.jouer(d, '1', {'type': 'abandonner'}))
        self.assertNotIn('positions', moteur.vue(d, '1'))

    def test_vrai_ou_faux_plus_rapide_a_deux(self):
        self.assertEqual(moteur.vue(moteur.nouvelle('vf', ['1', '2'], items()), '1')['duree'], 7)
        self.assertEqual(moteur.vue(moteur.nouvelle('vf', ['1'], items()), '1')['duree'], 15)
        d = moteur.nouvelle('vf', ['1', '2'], items())
        self.assertTrue(moteur.jouer(d, '1', {'type': 'temps', 'index': 0}, d['debut'] + 7.2))

    def test_action_verite(self):
        d = moteur.nouvelle('aov', ['1', '2'], {'action': ['A'] * 10, 'verite': ['V'] * 10}, premier='1')
        self.assertFalse(moteur.jouer(d, '2', {'type': 'choisir', 'valeur': 'action'}))
        for i in range(10):
            actif = '1' if i % 2 == 0 else '2'
            self.assertTrue(moteur.jouer(d, actif, {'type': 'choisir', 'valeur': 'verite'}))
            self.assertTrue(moteur.jouer(d, actif, {'type': 'ecrire', 'texte': 'oui'}))
            self.assertFalse(moteur.jouer(d, actif, {'type': 'valider'}))
            self.assertTrue(moteur.jouer(d, moteur.autre(actif), {'type': 'valider'}))
        self.assertEqual((d['phase'], d['score']), ('fini', {'1': 5, '2': 5}))
        moteur.vue(d, '1')

    def test_coups_invalides(self):
        for nom, contenu_ in (('quiz', items(1)), ('morpion', None), ('pfc', None),
                              ('aov', {'action': ['A'] * 10, 'verite': ['V'] * 10})):
            d = moteur.nouvelle(nom, ['1', '2'], contenu_)
            for coup in (None, [], 'x', {}, {'case': 99}, {'case': '1'}, {'case': True},
                         {'type': 'repondre', 'index': 0, 'choix': 50},
                         {'type': 'temps'}, {'type': 'choisir'}):
                self.assertFalse(moteur.jouer(d, '1', coup), (nom, coup))


class PartiesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('charger_jeux', stdout=StringIO())
        cls.abonne = Utilisateur.objects.create_user('abo', password='x', pseudonyme='abo')
        now = timezone.now()
        Abonnement.objects.create(utilisateur=cls.abonne, date_debut=now,
                                  date_fin=now + timezone.timedelta(days=30))
        cls.membre = Utilisateur.objects.create_user('B22', password='x', pseudonyme='B22')
        cls.d = Discussion.objects.create(participant1_user=cls.abonne, participant2_user=cls.membre)

    def jeu(self, slug):
        return Jeu.objects.get(slug=slug)

    def test_rechargement_sans_doublon_ni_ecrasement(self):
        q = QuestionJeu.objects.filter(jeu__slug='quiz-solo').first()
        q.texte, avant = 'Corrigée', QuestionJeu.objects.count()
        q.save()
        call_command('charger_jeux', stdout=StringIO())
        self.assertEqual(QuestionJeu.objects.count(), avant)
        q.refresh_from_db()
        self.assertEqual(q.texte, 'Corrigée')

    def test_invitation_et_intrus(self):
        aov = self.jeu('action-verite-duo')
        p = services.lancer(self.d, self.membre, '', aov.id)
        self.assertIsNone(services.repondre(self.d, self.membre, '', p.id, True))
        p = services.repondre(self.d, self.abonne, '', p.id, True)
        self.assertEqual(p.statut, 'en_cours')
        self.assertIsNone(services.vue_partie(p, self.abonne, '')['restantes'])
        self.assertIsNone(services.vue_partie(p, None, 'intrus'))
        self.assertIsNone(services.jouer(self.d, None, 'intrus', p.id, {'type': 'passer'}))

    def test_cinq_essais_par_jour_tous_jeux_ensemble(self):
        duo = list(Jeu.objects.filter(est_actif=True, mode='duo'))
        quiz, vf = self.jeu('quiz-solo'), self.jeu('vrai-ou-faux-solo')
        c3 = Utilisateur.objects.create_user('C3', pseudonyme='C3')
        d2 = Discussion.objects.create(participant1_user=c3, participant2_user=self.membre)

        def a_deux(d, jeu, lanceur, invite):
            p = services.lancer(d, lanceur, '', jeu.id)
            services.repondre(d, invite, '', p.id, True)
            return services.quitter(d, invite, '', p.id)

        def restantes():
            return [services.parties_restantes(u) for u in (self.membre, c3, self.abonne)]

        def vieillir(modele, **temps):
            modele.objects.update(cree_le=timezone.now() - timezone.timedelta(**temps))

        self.assertEqual(restantes(), [5, 5, None])
        p = services.lancer(d2, self.membre, '', duo[0].id)
        services.repondre(d2, c3, '', p.id, False)                # refusée : ne compte pas
        self.assertEqual(restantes(), [5, 5, None])
        a_deux(d2, duo[0], self.membre, c3)                       # compte pour les deux
        self.assertEqual(restantes(), [4, 4, None])
        a_deux(self.d, duo[1], self.abonne, self.membre)          # l'abonné ne perd rien, l'autre si
        self.assertEqual(restantes(), [3, 4, None])
        services.commencer_solo(quiz, self.membre, '')
        services.commencer_solo(quiz, self.membre, '')            # reprend la même : compte une fois
        self.assertEqual(restantes(), [2, 4, None])
        self.client.force_login(self.membre)
        self.assertContains(self.client.get('/jeux/'), 'Tu peux encore jouer 2 fois')
        en_attente = services.lancer(d2, c3, '', duo[2].id)
        a_deux(self.d, duo[2], self.membre, self.abonne)
        neuve = services.commencer_solo(vf, self.membre, '')
        self.assertEqual(services.commencer_solo(vf, self.membre, ''), neuve)   # double clic
        self.assertEqual(restantes(), [0, 4, None])

        # Tout est bloqué : à deux, seul, et même une partie quittée avant la fin
        PartieSolo.objects.update(cree_le=timezone.now() - timezone.timedelta(seconds=11))
        for refuse in (lambda: services.lancer(self.d, self.membre, '', duo[5].id),
                       lambda: services.commencer_solo(quiz, self.membre, ''),
                       lambda: services.commencer_solo(vf, self.membre, '')):
            with self.assertRaises(services.JeuRefuse) as refus:
                refuse()
            self.assertTrue(refus.exception.premium)
        self.assertEqual(self.client.get(f'/jeux/partie/{neuve.pk}/').status_code, 200)   # la 5e se termine
        r = self.client.get('/jeux/')
        self.assertContains(r, 'Tu as déjà joué 5 fois aujourd’hui')
        self.assertContains(r, 'S’abonner')
        # L'autre ne peut pas l'inviter : chacun a son message, personne ne perd d'essai
        for p in (services.repondre(d2, self.membre, '', en_attente.id, True),
                  services.lancer(d2, c3, '', duo[3].id)):
            self.assertEqual(p.statut, 'refusee')
            moi, lui = services.vue_partie(p, self.membre, ''), services.vue_partie(p, c3, '')
            self.assertEqual((moi['epuise'], lui['epuise']), ('moi', 'autre'))
            self.assertIn('à partir de 100 FCFA', moi['message'])
            self.assertIn('ne peut plus jouer', lui['message'])
        self.assertEqual(restantes(), [0, 4, None])
        vieillir(Partie, days=1)
        vieillir(PartieSolo, days=1)
        self.assertEqual(restantes(), [5, 5, None])
        self.assertContains(self.client.get('/jeux/'), 'Tu peux jouer 5 fois par jour en tout, sans abonnement')

    def test_quitter_previent_l_autre(self):
        p = services.lancer(self.d, self.abonne, '', self.jeu('morpion').id)
        services.repondre(self.d, self.membre, '', p.id, True)
        p = services.quitter(self.d, self.membre, '', p.id)
        vues = [services.vue_partie(p, u, '') for u in (self.membre, self.abonne)]
        self.assertEqual([(v['abandon'], v['jai_quitte']) for v in vues], [(True, True), (True, False)])

    @override_settings(PARTIES_GRATUITES_JOUR=99)
    def test_pas_de_repetition(self):
        vues = []
        for _ in range(60):
            p = services.lancer(self.d, self.abonne, '', self.jeu('quiz-duo').id)
            p = services.repondre(self.d, self.membre, '', p.id, True)
            vues += p.donnees['question_ids']
            services.quitter(self.d, self.membre, '', p.id)
        self.assertEqual(len(set(vues)), 600)
        p = services.lancer(self.d, self.abonne, '', self.jeu('quiz-duo').id)
        p = services.repondre(self.d, self.membre, '', p.id, True)
        self.assertEqual(set(p.donnees['question_ids']), set(vues[:10]))

    @override_settings(PARTIES_GRATUITES_JOUR=99)
    def test_tous_les_jeux_duo_demarrent(self):
        for jeu in Jeu.objects.filter(mode='duo', est_actif=True):
            p = services.lancer(self.d, self.abonne, '', jeu.id)
            p = services.repondre(self.d, self.membre, '', p.id, True)
            json.dumps(services.vue_partie(p, self.membre, ''))
            services.quitter(self.d, self.membre, '', p.id)

    def test_solo_complet_et_limite(self):
        self.client.force_login(self.membre)
        url = reverse('games:commencer_solo', args=['quiz-solo'])
        for _ in range(5):
            r = self.client.post(url)
            p = PartieSolo.objects.latest('id')
            self.assertRedirects(r, reverse('games:partie_solo', args=[p.id]))
            self.assertRedirects(self.client.post(url), r.url)  # reprend la même partie
            coup = reverse('games:coup_solo', args=[p.id])
            v = self.client.post(coup, json.dumps({'type': 'pret'}), content_type='application/json').json()
            self.assertEqual(v['etat']['phase'], 'question')
            for i in range(10):
                bonne = p.donnees['items'][i]['bonne']
                v = self.client.post(coup, json.dumps({'type': 'repondre', 'index': i, 'choix': bonne}),
                                     content_type='application/json').json()
                self.assertEqual(v['etat']['bonne'], bonne)
                v = self.client.post(coup, json.dumps({'type': 'suite', 'index': i}),
                                     content_type='application/json').json()
            self.assertEqual((v['statut'], v['etat']['score']['moi']), ('terminee', 10))
        self.assertRedirects(self.client.post(url), reverse('subscriptions:premium'))
        self.assertEqual(self.client_class().get(r.url).status_code, 404)

    def test_compte_obligatoire_pour_jouer(self):
        d = Discussion.objects.create(participant1_user=self.abonne, participant2_guest='g2')
        morpion = self.jeu('morpion').id
        with self.assertRaises(services.JeuRefuse) as refus:
            services.lancer(d, None, 'g2', morpion)
        self.assertTrue(refus.exception.connexion)
        p = services.lancer(d, self.abonne, '', morpion)
        with self.assertRaises(services.JeuRefuse):
            services.repondre(d, None, 'g2', p.id, True)
        p.refresh_from_db()
        self.assertEqual(p.statut, 'invitation')
        self.assertEqual(services.repondre(d, None, 'g2', p.id, False).statut, 'refusee')

    def test_quitter_seul_perd_la_partie(self):
        jeu = self.jeu('quiz-solo')
        p = services.commencer_solo(jeu, self.membre, '')
        self.assertEqual(services.commencer_solo(jeu, self.membre, ''), p)   # règles seulement : rien de perdu
        self.assertEqual(services.parties_restantes(self.membre), 4)
        services.jouer_solo(p.id, self.membre, '', {'type': 'pret'})
        nouvelle = services.commencer_solo(jeu, self.membre, '')
        self.assertNotEqual(nouvelle, p)
        self.assertEqual(('annonce' in nouvelle.donnees, nouvelle.score), (True, 0))
        self.assertEqual(services.parties_restantes(self.membre), 3)

    def test_seul_sans_mail(self):
        url = reverse('games:commencer_solo', args=['quiz-solo'])
        for reste in (4, 3, 2, 1, 0):
            r = self.client.post(url)
            self.assertRedirects(r, reverse('games:partie_solo', args=[PartieSolo.objects.latest('id').pk]))
            PartieSolo.objects.update(statut='terminee')
            moi = PartieSolo.objects.latest('id').joueur_user
            self.assertEqual((moi.sans_mail, services.parties_restantes(moi)), (True, reste))
        self.assertEqual(PartieSolo.objects.values('joueur_user').distinct().count(), 1)
        self.assertRedirects(self.client.post(url), reverse('subscriptions:premium'))

    @override_settings(PARTIES_GRATUITES_JOUR=99)
    def test_pseudo_jamais_envoye_a_l_autre(self):
        self.membre.pseudonyme = 'PSEUDO-SECRET'
        self.membre.save()
        for jeu in Jeu.objects.filter(mode='duo', est_actif=True):
            p = services.lancer(self.d, self.abonne, '', jeu.id)
            p = services.repondre(self.d, self.membre, '', p.id, True)
            self.assertNotIn('PSEUDO-SECRET', json.dumps(services.vue_partie(p, self.abonne, '')))
            services.quitter(self.d, self.membre, '', p.id)

    def test_memory(self):
        for niveau, paires in moteur.NIVEAUX.items():
            p = services.commencer_solo(self.jeu('memory'), self.abonne, '', niveau)
            self.assertEqual(len(p.donnees['cartes']), paires * 2)
            services.jouer_solo(p.id, self.abonne, '', {'type': 'pret'})
            services.jouer_solo(p.id, self.abonne, '', {'type': 'fini', 'coups': paires + 3})
            p.refresh_from_db()
            self.assertEqual(p.statut, 'terminee')

    def test_memory_temps_ecoule(self):
        for niveau, duree in (('facile', 45), ('moyen', 75), ('difficile', 120)):
            d = moteur.nouvelle('memory', ['1'], niveau=niveau)
            t, paires = d['debut'], moteur.NIVEAUX[niveau]
            self.assertEqual(moteur.vue(d, '1', t + 5)['restant'], duree - 5)
            self.assertFalse(moteur.jouer(d, '1', {'type': 'temps', 'coups': 9, 'trouvees': 3}, t + duree - 2))
            self.assertTrue(moteur.jouer(d, '1', {'type': 'temps', 'coups': 9, 'trouvees': 3}, t + duree + 1))
            v = moteur.vue(d, '1')
            self.assertEqual((v['phase'], v['gagne'], v['trouvees']), ('fini', False, 3))
            d = moteur.nouvelle('memory', ['1'], niveau=niveau)
            moteur.jouer(d, '1', {'type': 'fini', 'coups': paires}, d['debut'] + duree - 1)
            self.assertTrue(moteur.vue(d, '1')['gagne'])
        # Une partie commencée avant l'arrivée du temps se termine normalement
        d = moteur.nouvelle('memory', ['1'], niveau='facile')
        del d['debut'], d['duree']
        self.assertNotIn('restant', moteur.vue(d, '1'))
        self.assertTrue(moteur.jouer(d, '1', {'type': 'fini', 'coups': 9}))

    def test_pages(self):
        for connecte in (False, True):
            if connecte:
                self.client.force_login(self.abonne)
            for nom in ('home', 'games:liste', 'subscriptions:premium'):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
        self.assertContains(self.client.get(reverse('accounts:profil')), 'Déconnexion')
