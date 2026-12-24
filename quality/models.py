from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

class Supplier(models.Model):
    """Поставщик компонентов и его агрегированный рейтинг качества."""
    name=models.CharField("Название",max_length=200,unique=True)
    country=models.CharField("Страна",max_length=100)
    contact=models.CharField("Контакт",max_length=255,blank=True)
    rating=models.DecimalField("Рейтинг",max_digits=5,decimal_places=2,default=Decimal("100"))
    class Meta:
        verbose_name="Поставщик"; verbose_name_plural="Поставщики"; ordering=["name"]
        indexes=[models.Index(fields=["name"]),models.Index(fields=["country"])]
    def __str__(self): return self.name
    def recalculate_rating(self):
        """Пересчитывает рейтинг как процент годных единиц во всех партиях."""
        data=self.batches.aggregate(total=Sum("quantity"),bad=Sum("defective_quantity"))
        total=data["total"] or 0; bad=data["bad"] or 0
        self.rating=(Decimal(100) if not total else Decimal(total-bad)*100/Decimal(total)).quantize(Decimal("0.01"))
        self.save(update_fields=["rating"]); return self.rating

class Component(models.Model):
    """Справочник комплектующих станка с ЧПУ."""
    class Category(models.TextChoices):
        SPINDLE="spindle","Шпиндель"; BEARING="bearing","Подшипник"; SENSOR="sensor","Датчик"
        MOTOR="motor","Электродвигатель"; DRIVE="drive","Привод"; ELECTRONICS="electronics","Электроника"; OTHER="other","Другое"
    name=models.CharField("Название",max_length=200)
    category=models.CharField("Категория",max_length=30,choices=Category.choices,default=Category.OTHER)
    class Meta:
        verbose_name="Компонент"; verbose_name_plural="Компоненты"; ordering=["category","name"]
        constraints=[models.UniqueConstraint(fields=["name","category"],name="uq_component_name_category")]
    def __str__(self): return f"{self.name} ({self.get_category_display()})"

class Batch(models.Model):
    """Партия поставки с количеством брака и сертификатом."""
    supplier=models.ForeignKey(Supplier,on_delete=models.PROTECT,related_name="batches",verbose_name="Поставщик")
    component=models.ForeignKey(Component,on_delete=models.PROTECT,related_name="batches",verbose_name="Компонент")
    quantity=models.PositiveIntegerField("Количество",validators=[MinValueValidator(1)])
    delivery_date=models.DateField("Дата поставки",default=timezone.localdate)
    defective_quantity=models.PositiveIntegerField("Дефектных единиц",default=0)
    defect_rate=models.DecimalField("Процент брака",max_digits=6,decimal_places=2,default=Decimal("0"))
    certificate=models.FileField("Сертификат",upload_to="certificates/%Y/%m/",blank=True,null=True)
    class Meta:
        verbose_name="Партия"; verbose_name_plural="Партии"; ordering=["-delivery_date","-id"]
        indexes=[models.Index(fields=["delivery_date"]),models.Index(fields=["supplier","delivery_date"])]
    def __str__(self): return f"Партия #{self.pk or 'новая'} - {self.component}"
    def recalculate_defect_rate(self):
        """Пересчитывает долю дефектных единиц партии."""
        self.defect_rate=(Decimal(self.defective_quantity)*100/Decimal(self.quantity)).quantize(Decimal("0.01")) if self.quantity else Decimal("0")
        self.save(update_fields=["defective_quantity","defect_rate"]); return self.defect_rate

class Defect(models.Model):
    """Карточка обнаруженного дефекта партии."""
    class DefectType(models.TextChoices):
        DIMENSION="dimension","Отклонение размеров"; SURFACE="surface","Дефект поверхности"
        CRACK="crack","Трещина"; BEARING_NOISE="bearing_noise","Шум подшипника"
        ELECTRICAL="electrical","Электрическая неисправность"; SENSOR="sensor","Неисправность датчика"; OTHER="other","Другое"
    class Criticality(models.TextChoices):
        LOW="low","Низкая"; MEDIUM="medium","Средняя"; HIGH="high","Высокая"
    batch=models.ForeignKey(Batch,on_delete=models.CASCADE,related_name="defects",verbose_name="Партия")
    defect_type=models.CharField("Тип дефекта",max_length=30,choices=DefectType.choices)
    criticality=models.CharField("Критичность",max_length=10,choices=Criticality.choices,default=Criticality.MEDIUM)
    description=models.TextField("Описание",blank=True)
    photo=models.ImageField("Фото",upload_to="defects/%Y/%m/",blank=True,null=True)
    detected_at=models.DateTimeField("Дата обнаружения",default=timezone.now)
    class Meta:
        verbose_name="Дефект"; verbose_name_plural="Дефекты"; ordering=["-detected_at"]
        indexes=[models.Index(fields=["criticality","detected_at"]),models.Index(fields=["defect_type"])]
    def __str__(self): return f"{self.get_defect_type_display()} - партия #{self.batch_id}"
