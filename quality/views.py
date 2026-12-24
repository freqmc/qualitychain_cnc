import json,logging
from typing import Any
from django.contrib import messages
from django.db.models import Q
from django.http import HttpRequest,HttpResponse,JsonResponse
from django.views.decorators.http import require_POST,require_GET
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.decorators import method_decorator
from django.db.models import Sum
from django.shortcuts import render,redirect,get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import TemplateView,ListView,CreateView, DetailView
from quality.forms import SupplierForm,BatchForm,DefectForm,CSVUploadForm
from quality.models import Supplier,Batch,Defect
from quality.services.analytics import get_kpis,get_top_suppliers,get_chart_payloads,build_defect_chart,build_monthly_chart
from quality.services.business import synchronize_batch_quality
from quality.services.csv_import import import_batches_csv
from quality.services.ml import predict_defect_probability, get_model_status
from django.conf import settings
from pathlib import Path
import csv
logger=logging.getLogger(__name__)


ROLE_PERMISSIONS = {
    "Администратор": "all",
    "Контролёр ОТК": "all",
    "Оператор": "view",
}


class RoleRequiredMixin(LoginRequiredMixin):
    """Проверяет разрешения пользователя перед открытием страницы."""
    permission_required = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_superuser and not all(request.user.has_perm(p) for p in self.permission_required):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("Недостаточно прав для выполнения операции.")
        return super().dispatch(request, *args, **kwargs)


def require_permissions(*permissions):
    """Требует входа и заданных разрешений; при недостатке прав возвращает HTTP 403."""
    from functools import wraps
    from django.http import HttpResponseForbidden
    from django.shortcuts import resolve_url
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login
                return redirect_to_login(request.get_full_path(), resolve_url("login"))
            if request.user.is_superuser or all(request.user.has_perm(p) for p in permissions):
                return view(request, *args, **kwargs)
            return HttpResponseForbidden("Недостаточно прав для выполнения операции.")
        return wrapped
    return decorator

class DashboardView(RoleRequiredMixin,TemplateView):
    permission_required = ("quality.view_batch",)
    """Главная панель KPI, графиков и состояния ML."""
    template_name="quality/dashboard.html"
    def get_context_data(self,**kwargs:Any)->dict[str,Any]:
        """Формирует контекст dashboard через сервисный слой."""
        c=super().get_context_data(**kwargs)
        ml_status = get_model_status()
        c.update({"kpis":get_kpis(),"top_suppliers":get_top_suppliers(),
          "chart_data":get_chart_payloads(),"batches":Batch.objects.select_related("supplier","component").order_by("-delivery_date")[:200],
          "defect_types":Defect.DefectType.choices,"ml_status":ml_status})
        return c

class SearchableListView(RoleRequiredMixin,ListView):
    permission_required = ()
    """Базовый список с пагинацией и GET-поиском."""
    paginate_by=20; search_fields=()
    def get_queryset(self):
        """Фильтрует queryset по поисковой строке в разрешённых полях."""
        qs=super().get_queryset(); q=self.request.GET.get("q","").strip()
        if q:
            condition=Q()
            for field in self.search_fields: condition|=Q(**{field+"__icontains":q})
            qs=qs.filter(condition)
        return qs

class SupplierListView(SearchableListView):
    """Список поставщиков."""
    model=Supplier; template_name="quality/supplier_list.html"; context_object_name="suppliers"
    search_fields=("name","country","contact"); permission_required=("quality.view_supplier",)
class BatchListView(SearchableListView):
    """Список партий."""
    model=Batch; template_name="quality/batch_list.html"; context_object_name="batches"
    search_fields=("supplier__name","component__name"); permission_required=("quality.view_batch",)
    def get_queryset(self):
        """Оптимизирует выборку связанных объектов."""
        return super().get_queryset().select_related("supplier","component")
class DefectListView(SearchableListView):
    """Список дефектов с фильтром критичности."""
    model=Defect; template_name="quality/defect_list.html"; context_object_name="defects"
    search_fields=("description","batch__supplier__name","batch__component__name"); permission_required=("quality.view_defect",)
    def get_queryset(self):
        """Применяет параметр criticality из GET."""
        qs=super().get_queryset().select_related("batch","batch__supplier","batch__component")
        level=self.request.GET.get("criticality")
        return qs.filter(criticality=level) if level in Defect.Criticality.values else qs

class DefectDetailView(RoleRequiredMixin, DetailView):
    """Подробная карточка зарегистрированного дефекта."""
    model = Defect
    template_name = "quality/defect_detail.html"
    context_object_name = "defect"
    permission_required = ("quality.view_defect",)

    def get_queryset(self):
        return Defect.objects.select_related("batch", "batch__supplier", "batch__component")

class SupplierCreateView(RoleRequiredMixin,CreateView):
    permission_required=("quality.add_supplier",)
    """Создание поставщика."""
    model=Supplier; form_class=SupplierForm; template_name="quality/form.html"; success_url=reverse_lazy("quality:supplier-list")
class BatchCreateView(RoleRequiredMixin,CreateView):
    permission_required=("quality.add_batch",)
    """Создание партии и обновление агрегатов качества."""
    model = Batch
    form_class = BatchForm
    template_name = "quality/batch_form.html"
    success_url = reverse_lazy("quality:batch-list")

    def form_valid(self, form):
        """Сохраняет партию и обновляет показатели качества поставщика."""
        response = super().form_valid(form)
        self.object.recalculate_defect_rate()
        self.object.supplier.recalculate_rating()
        messages.success(self.request, f"Партия №{self.object.pk} успешно добавлена.")
        return response
class DefectCreateView(RoleRequiredMixin,CreateView):
    permission_required=("quality.add_defect",)
    """Создание дефекта с пересчётом партии и поставщика."""
    model=Defect; form_class=DefectForm; template_name="quality/form.html"; success_url=reverse_lazy("quality:defect-list")
    def form_valid(self,form):
        """После сохранения дефекта синхронизирует показатели качества."""
        response=super().form_valid(form); synchronize_batch_quality(self.object.batch); return response

@login_required
@require_permissions("quality.add_batch")
def import_csv_view(request:HttpRequest)->HttpResponse:
    """Принимает CSV и передаёт результат импорта через messages."""
    if request.method=="POST":
        form=CSVUploadForm(request.POST,request.FILES)
        if form.is_valid():
            result=import_batches_csv(form.cleaned_data["file"])
            if result["created"]: messages.success(request,f"Импортировано партий: {result['created']}.")
            for err in result["errors"]: messages.error(request,f"Строка {err['row']}: {err['error']}")
            return redirect("quality:import-csv")
    else: form=CSVUploadForm()
    return render(request,"quality/import_csv.html",{"form":form})

@login_required
@require_permissions("quality.view_batch")
def batch_prediction_view(request:HttpRequest,pk:int)->HttpResponse:
    """Отображает ML-прогноз для указанной партии."""
    batch=get_object_or_404(Batch.objects.select_related("supplier","component"),pk=pk)
    return render(request,"quality/prediction.html",{"batch":batch,"prediction":predict_defect_probability(batch)})

def custom_404(request:HttpRequest,exception:Exception)->HttpResponse:
    """Обработчик HTTP 404."""
    return render(request,"404.html",status=404)
def custom_500(request:HttpRequest)->HttpResponse:
    """Обработчик HTTP 500."""
    logger.error("Внутренняя ошибка HTTP 500")
    return render(request,"500.html",status=500)


@login_required
@require_POST
@require_permissions("quality.add_defect")
def create_defect_api(request:HttpRequest)->JsonResponse:
    """Создаёт дефект из модального окна и пересчитывает качество партии."""
    form=DefectForm(request.POST,request.FILES)
    if not form.is_valid():
        return JsonResponse({"ok":False,"errors":form.errors.get_json_data()},status=400)
    defect=form.save()
    synchronize_batch_quality(defect.batch)
    return JsonResponse({"ok":True,"message":"Дефект зарегистрирован.","defect_id":defect.pk,"defects_count":Defect.objects.count()})

@login_required
@require_GET
@require_permissions("quality.add_batch")
def export_report_csv(request:HttpRequest)->HttpResponse:
    """Выгружает партии и показатели качества в CSV."""
    response=HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"]='attachment; filename="qualitychain_report.csv"'
    response.write("\ufeff")
    writer=csv.writer(response,delimiter=";")
    writer.writerow(["ID партии","Поставщик","Страна","Компонент","Количество","Дефектных единиц","Брак, %","Дата поставки"])
    for b in Batch.objects.select_related("supplier","component").order_by("-delivery_date"):
        writer.writerow([b.pk,b.supplier.name,b.supplier.country,b.component.name,b.quantity,b.defective_quantity,b.defect_rate,b.delivery_date])
    return response
