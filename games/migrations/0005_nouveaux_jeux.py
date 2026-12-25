from django.db import migrations

TEXTES = [
    ('morpion', 'Grande grille avec des cases bloquées : aligne 4 signes avant l’autre.',
     'Tout est caché et mélangé : retrouve tes signes et aligne-en 4.'),
    ('compatibilite-duo', '10 questions et votre score de compatibilité.',
     '10 questions, puis votre score de compatibilité en %.'),
]


def appliquer(apps, schema_editor):
    Jeu, Partie = apps.get_model('games', 'Jeu'), apps.get_model('games', 'Partie')
    for slug, avant, apres in TEXTES:
        Jeu.objects.filter(slug=slug, description=avant).update(description=apres)
    # Les règles ont changé : les parties ouvertes avec l'ancienne version sont arrêtées
    for partie in Partie.objects.filter(jeu__moteur__in=('morpion', 'mensonge'), statut__in=('en_cours', 'invitation')):
        partie.donnees = {**(partie.donnees or {}), 'abandon': True}
        partie.statut = 'refusee' if partie.statut == 'invitation' else 'terminee'
        partie.save()
    # Masqué, pas supprimé
    Jeu.objects.filter(moteur='mensonge').update(moteur='', est_actif=False)


class Migration(migrations.Migration):
    dependencies = [('games', '0004_moteurs_cartes_mots')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]
