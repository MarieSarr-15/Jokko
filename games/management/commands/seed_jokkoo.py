"""Charge les localités du Sénégal et les jeux."""
from django.core.management import call_command
from django.core.management.base import BaseCommand

from matching.models import Localite, Region, Ville


LOCALITES = {
    'Dakar': {
        'Dakar': ['Plateau', 'Médina', 'Parcelles Assainies', 'Yoff', 'Ouakam', 'Almadies', 'Grand Yoff'],
        'Pikine': ['Pikine Est', 'Pikine Ouest', 'Thiaroye'],
        'Guédiawaye': ['Guédiawaye', 'Sam Notaire'],
        'Rufisque': ['Rufisque', 'Bargny'],
    },
    'Thiès': {
        'Thiès': ['Thiès Nord', 'Thiès Sud', 'Thiès Est'],
        'Mbour': ['Mbour', 'Saly', 'Nianing'],
        'Tivaouane': ['Tivaouane'],
    },
    'Saint-Louis': {
        'Saint-Louis': ['Saint-Louis', 'Sor'],
        'Dagana': ['Dagana', 'Richard-Toll'],
    },
    'Kaolack': {
        'Kaolack': ['Kaolack', 'Kahone'],
        'Nioro du Rip': ['Nioro'],
    },
    'Ziguinchor': {
        'Ziguinchor': ['Ziguinchor', 'Boucotte'],
        'Oussouye': ['Oussouye'],
        'Bignona': ['Bignona'],
    },
    'Diourbel': {
        'Diourbel': ['Diourbel'],
        'Touba': ['Touba', 'Mbacké'],
    },
    'Louga': {
        'Louga': ['Louga'],
        'Kébémer': ['Kébémer'],
    },
    'Fatick': {
        'Fatick': ['Fatick'],
        'Foundiougne': ['Foundiougne'],
    },
    'Kolda': {
        'Kolda': ['Kolda'],
        'Vélingara': ['Vélingara'],
    },
    'Tambacounda': {
        'Tambacounda': ['Tambacounda'],
        'Bakel': ['Bakel'],
    },
    'Kaffrine': {
        'Kaffrine': ['Kaffrine'],
    },
    'Kédougou': {
        'Kédougou': ['Kédougou'],
    },
    'Sédhiou': {
        'Sédhiou': ['Sédhiou'],
    },
    'Matam': {
        'Matam': ['Matam'],
        'Kanel': ['Kanel'],
    },
}


class Command(BaseCommand):
    help = 'Charge les localités du Sénégal et les jeux / questions démo'

    def handle(self, *args, **options):
        self.stdout.write('→ Localités…')
        for i, (region_nom, villes) in enumerate(LOCALITES.items()):
            region, _ = Region.objects.get_or_create(nom=region_nom, defaults={'ordre': i})
            for ville_nom, communes in villes.items():
                ville, _ = Ville.objects.get_or_create(nom=ville_nom, region=region)
                for commune in communes:
                    Localite.objects.get_or_create(nom=commune, ville=ville)
        self.stdout.write(self.style.SUCCESS(f'  {Region.objects.count()} régions, {Localite.objects.count()} localités'))

        call_command('charger_jeux', stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS('Seed Jokkoo terminé.'))
