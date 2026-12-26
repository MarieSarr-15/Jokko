from django.db import migrations


class Migration(migrations.Migration):
    """La limite n'est plus par jeu : 5 parties par jour en tout (PARTIES_GRATUITES_JOUR)."""
    dependencies = [('games', '0008_pierre_feuille')]
    operations = [migrations.RemoveField(model_name='jeu', name='limite_jour')]
