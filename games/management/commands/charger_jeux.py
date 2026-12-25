"""Installe les jeux et leurs questions. Peut être relancée sans danger."""
from django.core.management.base import BaseCommand
from django.db import transaction

from games.contenu import JEUX, cle, questions
from games.models import Jeu, QuestionJeu


class Command(BaseCommand):
    help = 'Installe les jeux et ajoute les questions manquantes, sans écraser tes corrections'

    @transaction.atomic
    def handle(self, *args, **options):
        # Les jeux de l'ancienne version (sans moteur) sont masqués, pas supprimés
        Jeu.objects.filter(moteur='').update(est_actif=False)
        contenu = questions()
        for ordre, (slug, nom, icone, moteur, mode, premium, limite, desc) in enumerate(JEUX):
            jeu, _ = Jeu.objects.get_or_create(slug=slug, defaults={
                'nom': nom, 'icone': icone, 'moteur': moteur, 'mode': mode,
                'is_premium': premium, 'limite_jour': limite, 'description': desc, 'ordre': ordre,
            })
            connues = set(jeu.questions.values_list('cle', flat=True))
            nouvelles = [
                QuestionJeu(jeu=jeu, cle=cle(q), ordre=i, **q)
                for i, q in enumerate(contenu.get(slug, [])) if cle(q) not in connues
            ]
            QuestionJeu.objects.bulk_create(nouvelles)
            self.stdout.write(f'{nom} ({mode}) : +{len(nouvelles)} questions')
        self.stdout.write(self.style.SUCCESS('Jeux installés.'))
