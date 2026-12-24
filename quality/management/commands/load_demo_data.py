from __future__ import annotations

import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from quality.models import Batch, Component, Defect, Supplier


DEMO_SUPPLIERS = [
    ("[DEMO] ВолгаПромКомплект", "Россия", "demo.volga@example.test"),
    ("[DEMO] СеверТехСнаб", "Россия", "demo.north@example.test"),
    ("[DEMO] MechaParts GmbH", "Германия", "demo.mecha@example.test"),
    ("[DEMO] Nippon Motion", "Япония", "demo.nippon@example.test"),
    ("[DEMO] Baltic Precision", "Польша", "demo.baltic@example.test"),
    ("[DEMO] УралЭлектро", "Россия", "demo.ural@example.test"),
]

DEMO_COMPONENTS = [
    ("[DEMO] Шпиндельный узел 12 кВт", Component.Category.SPINDLE),
    ("[DEMO] Подшипник высокоточный 7012", Component.Category.BEARING),
    ("[DEMO] Датчик положения линейный", Component.Category.SENSOR),
    ("[DEMO] Серводвигатель 2.3 кВт", Component.Category.MOTOR),
    ("[DEMO] Сервоусилитель 400 В", Component.Category.DRIVE),
    ("[DEMO] Контроллер ЧПУ 8 осей", Component.Category.ELECTRONICS),
    ("[DEMO] Шарико-винтовая передача", Component.Category.OTHER),
]

DEFECTS = [
    (Defect.DefectType.DIMENSION, "Отклонение размеров", "Размер вышел за пределы допуска по результатам входного контроля."),
    (Defect.DefectType.SURFACE, "Дефект поверхности", "Обнаружены следы обработки и локальные повреждения поверхности."),
    (Defect.DefectType.CRACK, "Трещина", "При визуальном осмотре выявлена микротрещина; компонент изолирован."),
    (Defect.DefectType.BEARING_NOISE, "Шум подшипника", "При проверке вращения зафиксирован повышенный шум."),
    (Defect.DefectType.ELECTRICAL, "Электрическая неисправность", "Параметры электрической проверки отличаются от паспортных."),
    (Defect.DefectType.SENSOR, "Неисправность датчика", "Датчик выдаёт нестабильный сигнал при контрольном измерении."),
    (Defect.DefectType.OTHER, "Другое", "Несоответствие выявлено при стандартной процедуре входного контроля."),
]


class Command(BaseCommand):
    help = "Создаёт реалистичные демонстрационные данные QualityChain CNC. Повторный запуск не дублирует данные."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить прежние демонстрационные записи перед загрузкой.")
        parser.add_argument("--batches", type=int, default=72, help="Количество демонстрационных партий (по умолчанию: 72).")

    @transaction.atomic
    def handle(self, *args, **options):
        count = options["batches"]
        if count < 30:
            self.stdout.write(self.style.WARNING("Для демонстрации ML рекомендуется не менее 30 партий; будет создано 30."))
            count = 30

        demo_supplier_names = [x[0] for x in DEMO_SUPPLIERS]
        demo_component_names = [x[0] for x in DEMO_COMPONENTS]

        if options["reset"]:
            Batch.objects.filter(supplier__name__in=demo_supplier_names).delete()
            Supplier.objects.filter(name__in=demo_supplier_names).delete()
            Component.objects.filter(name__in=demo_component_names, batches__isnull=True).delete()

        suppliers = []
        for name, country, email in DEMO_SUPPLIERS:
            supplier, _ = Supplier.objects.get_or_create(
                name=name, defaults={"country": country, "contact": email}
            )
            supplier.country = country
            supplier.contact = email
            supplier.save(update_fields=["country", "contact"])
            suppliers.append(supplier)

        components = []
        for name, category in DEMO_COMPONENTS:
            component, _ = Component.objects.get_or_create(name=name, category=category)
            components.append(component)

        # Если демонстрационные партии уже есть, команда остаётся идемпотентной.
        existing = Batch.objects.filter(supplier__name__in=demo_supplier_names).count()
        if existing and not options["reset"]:
            self.stdout.write(self.style.WARNING(
                f"Демонстрационные данные уже существуют ({existing} партий). "
                "Для полной перезагрузки используйте --reset."
            ))
            self._print_summary()
            return

        rng = random.Random(20261224)
        today = timezone.localdate()
        # Разные профили поставщиков создают заметную, но не искусственно идеальную картину.
        supplier_defect_bias = [0.035, 0.075, 0.018, 0.025, 0.055, 0.095]
        defect_weights = [
            (Defect.DefectType.DIMENSION, 25),
            (Defect.DefectType.SURFACE, 20),
            (Defect.DefectType.CRACK, 7),
            (Defect.DefectType.BEARING_NOISE, 13),
            (Defect.DefectType.ELECTRICAL, 15),
            (Defect.DefectType.SENSOR, 12),
            (Defect.DefectType.OTHER, 8),
        ]
        weight_values = [w for _, w in defect_weights]
        defect_type_values = [t for t, _ in defect_weights]

        for i in range(count):
            supplier_index = (i * 5 + rng.randrange(0, 3)) % len(suppliers)
            component_index = (i * 3 + rng.randrange(0, 4)) % len(components)
            supplier = suppliers[supplier_index]
            component = components[component_index]
            quantity = rng.choice([40, 60, 80, 100, 120, 150, 200, 250, 300, 400])
            # Чередование партий без брака и партий с браком даёт оба класса для ML.
            has_defect = (i % 5 != 0) and (rng.random() < 0.82)
            rate = supplier_defect_bias[supplier_index] + rng.uniform(0.0, 0.025)
            defective = max(1, round(quantity * rate)) if has_defect else 0
            defective = min(defective, max(1, quantity // 8))
            delivery_date = today - timedelta(days=rng.randint(0, 365))
            batch = Batch.objects.create(
                supplier=supplier,
                component=component,
                quantity=quantity,
                delivery_date=delivery_date,
                defective_quantity=defective,
                defect_rate=(Decimal(defective) * Decimal("100") / Decimal(quantity)).quantize(Decimal("0.01")),
            )

            for defect_index in range(defective):
                defect_type = rng.choices(defect_type_values, weights=weight_values, k=1)[0]
                if defect_type == Defect.DefectType.CRACK:
                    criticality = Defect.Criticality.HIGH
                else:
                    criticality = rng.choices(
                        [Defect.Criticality.LOW, Defect.Criticality.MEDIUM, Defect.Criticality.HIGH],
                        weights=[25, 55, 20], k=1
                    )[0]
                # Даты обнаружения находятся вблизи даты поступления партии.
                detected_date = delivery_date + timedelta(days=rng.randint(0, 5))
                detected_at = timezone.make_aware(datetime.combine(
                    detected_date, time(hour=rng.randint(8, 17), minute=rng.choice([0, 15, 30, 45]))
                ))
                label = next(item[1] for item in DEFECTS if item[0] == defect_type)
                Defect.objects.create(
                    batch=batch,
                    defect_type=defect_type,
                    criticality=criticality,
                    description=f"{label} Партия #{batch.pk}; единица {defect_index + 1} из {defective}.",
                    detected_at=detected_at,
                )

        for supplier in suppliers:
            supplier.recalculate_rating()

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные успешно созданы."))
        self._print_summary()
        self.stdout.write("\nСледующий шаг: python manage.py train_quality_model")

    def _print_summary(self):
        demo_names = [x[0] for x in DEMO_SUPPLIERS]
        batches = Batch.objects.filter(supplier__name__in=demo_names)
        self.stdout.write(f"Поставщиков: {Supplier.objects.filter(name__in=demo_names).count()}")
        self.stdout.write(f"Компонентов: {Component.objects.filter(name__in=[x[0] for x in DEMO_COMPONENTS]).count()}")
        self.stdout.write(f"Партий: {batches.count()}")
        self.stdout.write(f"Дефектных единиц: {sum(b.defective_quantity for b in batches)}")
        self.stdout.write(f"Записей о дефектах: {Defect.objects.filter(batch__in=batches).count()}")
