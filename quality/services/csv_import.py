from typing import Any
import pandas as pd
from django.db import transaction
from django.utils.dateparse import parse_date
from quality.models import Batch,Component,Supplier
REQUIRED={"supplier","country","component","category","quantity","delivery_date","defective_quantity"}
CATEGORIES={x[0] for x in Component.Category.choices}

def import_batches_csv(file_obj)->dict[str,Any]:
    """Импортирует CSV партий; некорректные строки возвращает с номерами строк.

    Формат даты YYYY-MM-DD. Неверные строки пропускаются, остальные сохраняются
    атомарно. Номера строк соответствуют физическим строкам CSV с заголовком.
    """
    errors=[]
    try: df=pd.read_csv(file_obj,dtype=str,keep_default_na=False,encoding="utf-8-sig")
    except Exception as exc: return {"created":0,"errors":[{"row":0,"error":f"Не удалось прочитать CSV: {exc}"}]}
    missing=REQUIRED-set(df.columns)
    if missing: return {"created":0,"errors":[{"row":1,"error":f"Отсутствуют колонки: {', '.join(sorted(missing))}"}]}
    valid=[]
    for idx,r in df.iterrows():
        line=int(idx)+2
        try:
            q=int(r["quantity"]); bad=int(r["defective_quantity"]); date=parse_date(r["delivery_date"].strip())
            if not all(r[k].strip() for k in ("supplier","country","component")): raise ValueError("Поставщик, страна и компонент обязательны.")
            if r["category"].strip() not in CATEGORIES: raise ValueError("Недопустимая категория компонента.")
            if q<=0 or bad<0 or bad>q: raise ValueError("Количество должно быть > 0, брак - от 0 до количества.")
            if date is None: raise ValueError("Дата должна иметь формат YYYY-MM-DD.")
            valid.append((r,q,bad,date))
        except (ValueError,TypeError) as exc: errors.append({"row":line,"error":str(exc)})
    created=0
    try:
        with transaction.atomic():
            for r,q,bad,date in valid:
                s,_=Supplier.objects.get_or_create(name=r["supplier"].strip(),defaults={"country":r["country"].strip()})
                c,_=Component.objects.get_or_create(name=r["component"].strip(),category=r["category"].strip())
                Batch.objects.create(supplier=s,component=c,quantity=q,defective_quantity=bad,delivery_date=date,
                                     defect_rate=round(bad*100/q,2))
                s.recalculate_rating(); created+=1
    except Exception as exc:
        return {"created":0,"errors":errors+[{"row":0,"error":f"Транзакция отменена: {exc}"}]}
    return {"created":created,"errors":errors}
