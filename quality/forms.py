from django import forms
from quality.models import Supplier,Batch,Defect
class BootstrapModelForm(forms.ModelForm):
    """Добавляет Bootstrap 5 классы ко всем полям ModelForm."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for f in self.fields.values(): f.widget.attrs["class"]=(f.widget.attrs.get("class","")+" form-control").strip()
class SupplierForm(BootstrapModelForm):
    """Форма поставщика."""
    class Meta: model=Supplier; fields=["name","country","contact"]
class BatchForm(BootstrapModelForm):
    """Форма регистрации новой партии поставки."""
    class Meta:
        model = Batch
        fields = ["supplier", "component", "quantity", "delivery_date", "certificate"]
        labels = {
            "supplier": "Поставщик",
            "component": "Компонент",
            "quantity": "Количество компонентов",
            "delivery_date": "Дата поставки",
            "certificate": "Сертификат качества",
        }
        help_texts = {
            "supplier": "Выберите компанию, от которой поступила партия.",
            "component": "Укажите тип комплектующего в этой поставке.",
            "quantity": "Общее количество единиц в партии. Укажите число больше нуля.",
            "delivery_date": "Фактическая дата поступления компонентов.",
            "certificate": "Прикрепите PDF или изображение сертификата (необязательно).",
        }
        widgets = {
            "delivery_date": forms.DateInput(attrs={"type": "date"}),
            "quantity": forms.NumberInput(attrs={"min": "1", "step": "1", "placeholder": "Например, 250"}),
            "certificate": forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg"}),
        }

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity < 1:
            raise forms.ValidationError("Количество должно быть не меньше 1.")
        return quantity
class DefectForm(BootstrapModelForm):
    """Форма дефекта."""
    class Meta: model=Defect; fields=["batch","defect_type","criticality","description","photo"]
class CSVUploadForm(forms.Form):
    """Форма загрузки CSV с ограничением расширения и размера."""
    file=forms.FileField(widget=forms.ClearableFileInput(attrs={"class":"form-control"}))
    def clean_file(self):
        """Проверяет тип и размер загружаемого файла."""
        f=self.cleaned_data["file"]
        if not f.name.lower().endswith(".csv"): raise forms.ValidationError("Разрешены только CSV-файлы.")
        if f.size>10*1024*1024: raise forms.ValidationError("Максимальный размер файла - 10 МБ.")
        return f
