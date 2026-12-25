from django.db import migrations

TEXTES = [
    ('morpion', 'Aligne trois signes avant l’autre.',
     'Grande grille avec des cases bloquées : aligne 4 signes avant l’autre.'),
    ('vrai-ou-faux-duo', '10 affirmations à juger. Le meilleur score gagne.',
     '10 affirmations, 7 secondes chacune. Le meilleur score gagne.'),
]


def appliquer(apps, schema_editor):
    # Une description corrigée à la main dans l'admin n'est pas touchée
    for slug, avant, apres in TEXTES:
        apps.get_model('games', 'Jeu').objects.filter(slug=slug, description=avant).update(description=apres)


class Migration(migrations.Migration):
    dependencies = [('games', '0002_jeu_limite_jour_jeu_mode_jeu_moteur_and_more')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]
