from __future__ import annotations
import logging
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import joblib
import pandas as pd
from django.conf import settings
from django.db.models import Sum
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score,roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from quality.models import Batch
logger=logging.getLogger(__name__)
FEATURES=["supplier_history_rate","component_category","quantity"]

def _make_dataset()->pd.DataFrame:
    """Формирует признаки партий и целевую метку наличия брака."""
    rows=[]
    for b in Batch.objects.select_related("supplier","component").all():
        h=Batch.objects.filter(supplier_id=b.supplier_id,delivery_date__lt=b.delivery_date).aggregate(t=Sum("quantity"),d=Sum("defective_quantity"))
        total=h["t"] or 0; bad=h["d"] or 0
        rows.append({"supplier_history_rate":bad/total if total else 0.0,"component_category":b.component.category,
                     "quantity":b.quantity,"target":int(b.defective_quantity>0)})
    return pd.DataFrame(rows)

def train_model()->dict[str,Any]:
    """Обучает RandomForest и сохраняет pipeline; при малом датасете деградирует без исключения."""
    try:
        df=_make_dataset(); min_rows=int(getattr(settings,"ML_MIN_ROWS",30))
        path = Path(settings.ML_MODEL_PATH)
        metrics_path = path.with_suffix(".metrics.json")
        if len(df)<min_rows or df["target"].nunique()<2:
            insufficient = {"status":"insufficient_data", "trained":False, "metrics_available":False,
                            "samples":int(len(df)), "accuracy":None, "auc":None,
                            "accuracy_percent":None, "auc_percent":None, "trained_at":None,
                            "message":"Недостаточно партий или в выборке только один класс."}
            metrics_path.parent.mkdir(parents=True, exist_ok=True)
            metrics_path.write_text(json.dumps(insufficient, ensure_ascii=False, indent=2), encoding="utf-8")
            return insufficient
        X=df[FEATURES]; y=df["target"]
        strat=y if y.value_counts().min()>=2 else None
        Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=float(getattr(settings,"ML_TEST_SIZE",.25)),
                                         random_state=int(getattr(settings,"ML_RANDOM_STATE",42)),stratify=strat)
        prep=ColumnTransformer([("cat",OneHotEncoder(handle_unknown="ignore"),["component_category"]),
                                ("num","passthrough",["supplier_history_rate","quantity"])])
        model=Pipeline([("prep",prep),("rf",RandomForestClassifier(n_estimators=250,max_depth=8,
                         min_samples_leaf=2,class_weight="balanced",random_state=42,n_jobs=-1))])
        model.fit(Xtr,ytr); pred=model.predict(Xte); proba=model.predict_proba(Xte)[:,1]
        acc=float(accuracy_score(yte,pred)); auc=float(roc_auc_score(yte,proba)) if yte.nunique()==2 else None
        path.parent.mkdir(parents=True,exist_ok=True)
        joblib.dump({"pipeline":model,"features":FEATURES,"version":1},path)
        metrics = {
            "status": "trained", "trained": True, "samples": int(len(df)),
            "accuracy": round(acc, 4), "auc": round(auc, 4) if auc is not None else None,
            "accuracy_percent": round(acc * 100, 2),
            "auc_percent": round(auc * 100, 2) if auc is not None else None,
            "metrics_available": True,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        return metrics
    except Exception:
        logger.exception("Ошибка обучения ML-модели")
        return {"status":"error","trained":False,"message":"Ошибка обучения; подробности в error.log."}

def get_model_status() -> dict[str, Any]:
    """Возвращает сохранённые метрики последнего обучения без повторного обучения."""
    path = Path(settings.ML_MODEL_PATH)
    metrics_path = path.with_suffix(".metrics.json")
    if not metrics_path.exists():
        return {
            "trained": False, "status": "metrics_missing", "metrics_available": False,
            "samples": Batch.objects.count(), "accuracy": None, "auc": None,
            "accuracy_percent": None, "auc_percent": None, "trained_at": None,
        }
    try:
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        metrics["metrics_available"] = bool(metrics.get("metrics_available", metrics.get("trained", False)))
        metrics["trained"] = bool(metrics.get("trained", False)) and path.exists()
        if metrics.get("accuracy_percent") is None and metrics.get("accuracy") is not None:
            metrics["accuracy_percent"] = round(float(metrics["accuracy"]) * 100, 2)
        if metrics.get("auc_percent") is None and metrics.get("auc") is not None:
            metrics["auc_percent"] = round(float(metrics["auc"]) * 100, 2)
        raw_date = metrics.get("trained_at")
        if raw_date:
            try:
                metrics["trained_at_display"] = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone().strftime("%d.%m.%Y %H:%M")
            except (ValueError, TypeError):
                metrics["trained_at_display"] = raw_date
        return metrics
    except (OSError, ValueError, TypeError):
        logger.exception("Не удалось прочитать метрики ML-модели")
        return {
            "trained": path.exists(), "status": "metrics_invalid", "metrics_available": False,
            "samples": Batch.objects.count(), "accuracy": None, "auc": None,
            "accuracy_percent": None, "auc_percent": None, "trained_at": None,
        }


def predict_defect_probability(batch_instance:Batch)->dict[str,Any]:
    """Предсказывает вероятность партии с браком и категорию риска."""
    path=Path(settings.ML_MODEL_PATH)
    if not path.exists(): return {"available":False,"probability":None,"risk":"Недоступен","message":"Модель ещё не обучена."}
    try:
        h=Batch.objects.filter(supplier_id=batch_instance.supplier_id,delivery_date__lt=batch_instance.delivery_date).aggregate(t=Sum("quantity"),d=Sum("defective_quantity"))
        total=h["t"] or 0; bad=h["d"] or 0
        X=pd.DataFrame([{"supplier_history_rate":bad/total if total else 0.0,
                         "component_category":batch_instance.component.category,"quantity":batch_instance.quantity}],columns=FEATURES)
        artifact=joblib.load(path); p=float(artifact["pipeline"].predict_proba(X)[0,1])
        return {"available":True,"probability":round(p,4),"risk":"Низкий" if p<.25 else "Средний" if p<.60 else "Высокий","message":""}
    except Exception:
        logger.exception("Ошибка прогноза для партии %s",batch_instance.pk)
        return {"available":False,"probability":None,"risk":"Недоступен","message":"Не удалось выполнить прогноз."}
