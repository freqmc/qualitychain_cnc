from django.core.management.base import BaseCommand
from quality.services.ml import train_model

class Command(BaseCommand):
    help = "Обучает модель прогнозирования дефектов"
    def handle(self, *args, **options):
        result = train_model()
        self.stdout.write(self.style.SUCCESS(str(result)))
