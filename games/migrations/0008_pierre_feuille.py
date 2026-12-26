from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('games', '0007_deux_parties_par_jour')]
    operations = [
        migrations.AlterField(
            model_name='jeu', name='moteur',
            field=models.CharField('Moteur', max_length=20, blank=True, choices=[
                ('quiz', 'Quiz'), ('vf', 'Vrai ou faux'), ('calcul', 'Calcul rapide'), ('morpion', 'Morpion'),
                ('pfc', 'Pierre, feuille, ciseaux'), ('aov', 'Action ou vérité'), ('preferes', 'Tu préfères'),
                ('compat', 'Compatibilité'), ('memory', 'Memory'), ('mots', 'Mots mêlés')]),
        ),
    ]
