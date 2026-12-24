from pathlib import Path
import os
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "unsafe-dev-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"  # True по умолчанию для локального запуска
ALLOWED_HOSTS = [x.strip() for x in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if x.strip()]
INSTALLED_APPS = ["django.contrib.admin","django.contrib.auth","django.contrib.contenttypes","django.contrib.sessions","django.contrib.messages","django.contrib.staticfiles","quality.apps.QualityConfig"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware","django.contrib.sessions.middleware.SessionMiddleware","django.middleware.common.CommonMiddleware","django.middleware.csrf.CsrfViewMiddleware","django.contrib.auth.middleware.AuthenticationMiddleware","django.contrib.messages.middleware.MessageMiddleware","django.middleware.clickjacking.XFrameOptionsMiddleware"]
ROOT_URLCONF = "qualitychain.urls"
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/accounts/login/"
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates","DIRS":[BASE_DIR/"templates"],"APP_DIRS":True,"OPTIONS":{"context_processors":["django.template.context_processors.debug","django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "qualitychain.wsgi.application"
ASGI_APPLICATION = "qualitychain.asgi.application"
DATABASES = {"default":{"ENGINE":"django.db.backends.mysql","NAME":os.getenv("DB_NAME","qualitychain"),"USER":os.getenv("DB_USER","qualitychain_user"),"PASSWORD":os.getenv("DB_PASSWORD","111"),"HOST":os.getenv("DB_HOST","127.0.0.1"),"PORT":os.getenv("DB_PORT","3306"),"OPTIONS":{"charset":"utf8mb4","init_command":"SET sql_mode='STRICT_TRANS_TABLES'"},"CONN_MAX_AGE":60}}
AUTH_PASSWORD_VALIDATORS = [{"NAME":"django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},{"NAME":"django.contrib.auth.password_validation.MinimumLengthValidator"},{"NAME":"django.contrib.auth.password_validation.CommonPasswordValidator"},{"NAME":"django.contrib.auth.password_validation.NumericPasswordValidator"}]
LANGUAGE_CODE="ru-ru"; TIME_ZONE="Europe/Moscow"; USE_I18N=True; USE_TZ=True
STATIC_URL="/static/"; STATIC_ROOT=BASE_DIR/"staticfiles"; STATICFILES_DIRS=[BASE_DIR/"static"]; MEDIA_URL="/media/"; MEDIA_ROOT=BASE_DIR/"media"
DEFAULT_AUTO_FIELD="django.db.models.BigAutoField"
ML_MODEL_PATH=BASE_DIR/"models_store"/"defect_model.joblib"
ML_MIN_ROWS=30; ML_TEST_SIZE=0.25; ML_RANDOM_STATE=42
LOGGING={"version":1,"disable_existing_loggers":False,"formatters":{"verbose":{"format":"%(asctime)s %(levelname)s %(name)s: %(message)s"}},"handlers":{"console":{"class":"logging.StreamHandler","level":"INFO"},"error_file":{"class":"logging.FileHandler","filename":BASE_DIR/"error.log","level":"ERROR","formatter":"verbose","encoding":"utf-8"}},"root":{"handlers":["console","error_file"],"level":"INFO"}}
