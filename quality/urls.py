from django.urls import path
from quality import views
app_name="quality"
urlpatterns=[path("",views.DashboardView.as_view(),name="dashboard"),path("api/defects/create/",views.create_defect_api,name="defect-create-api"),path("export/report.csv",views.export_report_csv,name="export-report"),
 path("suppliers/",views.SupplierListView.as_view(),name="supplier-list"),path("suppliers/add/",views.SupplierCreateView.as_view(),name="supplier-create"),
 path("batches/",views.BatchListView.as_view(),name="batch-list"),path("batches/add/",views.BatchCreateView.as_view(),name="batch-create"),
 path("batches/<int:pk>/prediction/",views.batch_prediction_view,name="batch-prediction"),
 path("defects/",views.DefectListView.as_view(),name="defect-list"),path("defects/<int:pk>/",views.DefectDetailView.as_view(),name="defect-detail"),path("defects/add/",views.DefectCreateView.as_view(),name="defect-create"),
 path("import/csv/",views.import_csv_view,name="import-csv")]
