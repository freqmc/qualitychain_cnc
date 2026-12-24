from __future__ import annotations
import base64
from io import BytesIO
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from django.db.models import Count, Sum, Avg
from django.db.models.functions import TruncMonth
from quality.models import Batch, Defect, Supplier

def get_kpis() -> dict[str,Any]:
    """Возвращает KPI по поставщикам, партиям, объёму и браку."""
    x=Batch.objects.aggregate(batches=Count("id"),units=Sum("quantity"),bad=Sum("defective_quantity"),avg=Avg("defect_rate"))
    units=x["units"] or 0; bad=x["bad"] or 0
    return {"batches_count":x["batches"] or 0,"units_count":units,"defective_units":bad,
            "defect_rate":round(bad*100/units,2) if units else 0.0,
            "average_batch_defect_rate":round(float(x["avg"] or 0),2),
            "suppliers_count":Supplier.objects.count(),"defects_count":Defect.objects.count()}

def get_top_suppliers(limit:int=5)->list[dict[str,Any]]:
    """Возвращает лучших поставщиков по рейтингу и объёму."""
    return list(Supplier.objects.annotate(batches_count=Count("batches"),units=Sum("batches__quantity"))
                .order_by("-rating","-units").values("id","name","country","rating","batches_count","units")[:limit])

def get_supplier_defect_rates(limit:int=5)->list[dict[str,Any]]:
    """Возвращает поставщиков с наибольшей долей дефектных единиц."""
    rows=Supplier.objects.annotate(units=Sum("batches__quantity"),bad=Sum("batches__defective_quantity"))
    result=[]
    for row in rows:
        units=row.units or 0; bad=row.bad or 0
        if units:
            result.append({"name":row.name,"rate":round(bad*100/units,2)})
    return sorted(result,key=lambda x:x["rate"],reverse=True)[:limit]

DEFECT_TYPE_LABELS = {
    "dimension": "Отклонение размеров",
    "surface": "Дефект поверхности",
    "crack": "Трещина",
    "bearing_noise": "Шум подшипника",
    "electrical": "Электрическая неисправность",
    "sensor": "Неисправность датчика",
    "other": "Другое",
}


def get_defect_distribution() -> list[dict[str, Any]]:
    """Возвращает распределение записей о дефектах с русскими названиями."""
    rows = Defect.objects.values("defect_type").annotate(total=Count("id")).order_by("-total")
    return [
        {
            "defect_type": row["defect_type"],
            "label": DEFECT_TYPE_LABELS.get(row["defect_type"], "Другое"),
            "total": int(row["total"] or 0),
        }
        for row in rows
    ]


def get_monthly_dynamics(months: int = 12) -> list[dict[str, Any]]:
    """Возвращает помесячные объёмы и взвешенную долю брака."""
    rows = list(
        Batch.objects.annotate(month=TruncMonth("delivery_date"))
        .values("month")
        .annotate(
            batches=Count("id"),
            units=Sum("quantity"),
            defective=Sum("defective_quantity"),
        )
        .order_by("month")
    )
    rows = rows[-months:] if months > 0 else rows
    for row in rows:
        units = int(row["units"] or 0)
        defective = int(row["defective"] or 0)
        row["units"] = units
        row["defective"] = defective
        row["batches"] = int(row["batches"] or 0)
        row["defect_rate"] = round(defective * 100 / units, 3) if units else 0.0
    return rows

def _encode_plot(fig)->str:
    """Кодирует PNG-график Matplotlib в base64."""
    buf=BytesIO(); fig.savefig(buf,format="png",dpi=130,bbox_inches="tight"); plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")

def build_defect_chart()->str:
    """Строит PNG-диаграмму распределения дефектов."""
    rows=get_defect_distribution(); fig,ax=plt.subplots(figsize=(8,4))
    if rows:
        ax.bar([r["defect_type"] for r in rows],[r["total"] for r in rows]); ax.tick_params(axis="x",rotation=25)
    else: ax.text(.5,.5,"Нет данных о дефектах",ha="center",va="center"); ax.set_axis_off()
    ax.set_title("Распределение дефектов"); return _encode_plot(fig)

def build_monthly_chart()->str:
    """Строит PNG-график дефектных единиц по месяцам."""
    rows=get_monthly_dynamics(); fig,ax=plt.subplots(figsize=(8,4))
    if rows:
        ax.plot([r["month"].strftime("%m.%Y") for r in rows],[r["defective"] or 0 for r in rows],marker="o")
        ax.tick_params(axis="x",rotation=25)
    else: ax.text(.5,.5,"Нет данных о поставках",ha="center",va="center"); ax.set_axis_off()
    ax.set_title("Динамика брака"); return _encode_plot(fig)

def get_chart_payloads() -> dict[str, Any]:
    """Формирует согласованные данные для всех графиков dashboard."""
    defects = get_defect_distribution()
    monthly = get_monthly_dynamics()
    suppliers = get_supplier_defect_rates()
    return {
        "suppliers": {
            "labels": [item["name"] for item in suppliers],
            "datasets": [{"label": "Процент брака", "data": [item["rate"] for item in suppliers]}],
        },
        "defects": {
            "labels": [item["label"] for item in defects],
            "codes": [item["defect_type"] for item in defects],
            "datasets": [{"label": "Количество дефектов", "data": [item["total"] for item in defects]}],
        },
        "monthly": {
            "labels": [item["month"].strftime("%m.%Y") for item in monthly],
            "datasets": [
                {"label": "Партии", "data": [item["batches"] for item in monthly]},
                {"label": "Дефектные единицы", "data": [item["defective"] for item in monthly]},
                {"label": "Доля брака", "data": [item["defect_rate"] for item in monthly]},
            ],
        },
    }
