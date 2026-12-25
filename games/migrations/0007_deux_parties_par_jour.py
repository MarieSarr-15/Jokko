from django.db import migrations


def appliquer(apps, schema_editor):
    Jeu, Partie = apps.get_model('games', 'Jeu'), apps.get_model('games', 'Partie')
    # Tous les jeux : ouverts à tous, 2 parties par jour sans Premium
    Jeu.objects.exclude(moteur='').update(is_premium=False, limite_jour=2)
    Jeu.objects.filter(
        slug='morpion', description='Les ✕ sont cachés : trouve-en plus que l’autre en 2 minutes.',
    ).update(description='64 cases, 3 secondes par tour : trouve plus de ✕ que l’autre.')
    # La grille a changé : les parties ouvertes avec l'ancienne sont arrêtées
    for partie in Partie.objects.filter(jeu__moteur='morpion', statut='en_cours'):
        partie.donnees = {**(partie.donnees or {}), 'abandon': True}
        partie.statut = 'terminee'
        partie.save()


class Migration(migrations.Migration):
    dependencies = [('games', '0006_moteurs_sans_cartes')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]
