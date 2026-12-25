from django.db import transaction
from quality.models import Batch, Supplier

@transaction.atomic
def synchronize_batch_quality(batch: Batch) -> None:
    batch.defective_quantity=min(batch.defects.count(),batch.quantity)
    batch.recalculate_defect_rate()
    Supplier.objects.select_for_update().get(pk=batch.supplier_id).recalculate_rating()
