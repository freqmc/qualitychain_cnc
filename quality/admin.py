from django.contrib import admin
from quality.models import Supplier,Component,Batch,Defect
@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    """Настройка админки поставщиков."""
    list_display=("name","country","rating"); search_fields=("name","country")
@admin.register(Component)
class ComponentAdmin(admin.ModelAdmin):
    """Настройка админки компонентов."""
    list_display=("name","category"); list_filter=("category",); search_fields=("name",)
@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    """Настройка админки партий."""
    list_display=("id","supplier","component","quantity","defective_quantity","defect_rate","delivery_date")
    list_filter=("delivery_date","component__category"); search_fields=("supplier__name","component__name")
@admin.register(Defect)
class DefectAdmin(admin.ModelAdmin):
    """Настройка админки дефектов."""
    list_display=("id","batch","defect_type","criticality","detected_at"); list_filter=("criticality","defect_type")
