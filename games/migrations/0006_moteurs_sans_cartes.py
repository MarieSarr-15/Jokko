from django.db import migrations, models


def appliquer(apps, schema_editor):
    Jeu, Partie = apps.get_model('games', 'Jeu'), apps.get_model('games', 'Partie')
    Jeu.objects.filter(slug='morpion', description='Tout est caché et mélangé : retrouve tes signes et aligne-en 4.').update(
        description='Les ✕ sont cachés : trouve-en plus que l’autre en 2 minutes.')
    # Les règles ont changé : les parties ouvertes avec l'ancienne version sont arrêtées
    for partie in Partie.objects.filter(jeu__moteur__in=('morpion', 'cartes'), statut__in=('en_cours', 'invitation')):
        partie.donnees = {**(partie.donnees or {}), 'abandon': True}
        partie.statut = 'refusee' if partie.statut == 'invitation' else 'terminee'
        partie.save()
    # Masqué, pas supprimé
    Jeu.objects.filter(moteur='cartes').update(moteur='', est_actif=False)


class Migration(migrations.Migration):
    dependencies = [('games', '0005_nouveaux_jeux')]
    operations = [
        migrations.RunPython(appliquer, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='jeu', name='moteur',
            field=models.CharField('Moteur', max_length=20, blank=True, choices=[
                ('quiz', 'Quiz'), ('vf', 'Vrai ou faux'), ('calcul', 'Calcul rapide'), ('morpion', 'Morpion'),
                ('aov', 'Action ou vérité'), ('preferes', 'Tu préfères'), ('compat', 'Compatibilité'),
                ('memory', 'Memory'), ('mots', 'Mots mêlés')]),
        ),
    ]
