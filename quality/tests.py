from django.test import TestCase
from quality.models import Supplier,Component,Batch,Defect
from quality.services.business import synchronize_batch_quality
class QualityCalculationTests(TestCase):
    """Проверки пересчёта брака и рейтинга поставщика."""
    def test_defect_updates_quality_metrics(self):
        """Один дефект в партии из десяти деталей даёт 10 процентов брака."""
        s=Supplier.objects.create(name="Тест",country="Россия")
        c=Component.objects.create(name="Шпиндель",category=Component.Category.SPINDLE)
        b=Batch.objects.create(supplier=s,component=c,quantity=10)
        Defect.objects.create(batch=b,defect_type=Defect.DefectType.CRACK)
        synchronize_batch_quality(b); b.refresh_from_db(); s.refresh_from_db()
        self.assertEqual(b.defective_quantity,1); self.assertEqual(b.defect_rate,10); self.assertEqual(s.rating,90)
