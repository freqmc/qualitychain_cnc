# QualityChain CNC - backend

## Архитектурные решения и ограничения
- `models.py` содержит схему и простые методы пересчёта; бизнес-синхронизация вынесена в `services/business.py`.
- Рейтинг поставщика = доля годных единиц по всем его партиям.
- Одна запись `Defect` считается одной дефектной единицей. Если дефект может затронуть несколько изделий, добавьте `affected_quantity`.
- ML классифицирует партию как имеющую/не имеющую хотя бы одну дефектную единицу. Это не регрессия процента брака.
- `train_model()` безопасно возвращает `insufficient_data`, если выборка мала или в ней один класс. Для production не запускайте обучение на каждом dashboard-запросе: вынесите в management command/Celery и сохраняйте метрики/версию модели.
- Загружайте только доверенные joblib-файлы: десериализация pickle может выполнять код.

## Установка
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```
Создайте базу и пользователя в MariaDB:
```sql
CREATE DATABASE qualitychain CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'qualitychain_user'@'localhost' IDENTIFIED BY 'strong-password';
GRANT ALL PRIVILEGES ON qualitychain.* TO 'qualitychain_user'@'localhost';
FLUSH PRIVILEGES;
```
Настройте переменные окружения `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`. Не храните секреты в репозитории.
```bash
python manage.py makemigrations quality
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## CSV
Заголовки: `supplier,country,component,category,quantity,delivery_date,defective_quantity`
Дата: `YYYY-MM-DD`. Допустимые категории: `spindle,bearing,sensor,motor,drive,electronics,other`.

## Перед промышленным запуском
Настроить HTTPS, `DEBUG=False`, роли и права доступа, аудит изменений, резервное копирование, антивирусную проверку файлов, ограничения MIME-типа, внешнее хранилище media, мониторинг и журналирование. Для ML применить временное разделение train/test, проверить утечки признаков и контролировать дрейф данных.


## Подключённый веб-интерфейс
- Главная панель использует реальные агрегаты из MariaDB и JSON-данные аналитики.
- Модальное окно дефекта отправляет multipart POST в `api/defects/create/` с CSRF-защитой; создание доступно авторизованным пользователям.
- Экспорт CSV доступен авторизованным пользователям по `/export/report.csv`.
- Поставщики, партии, дефекты, CSV-импорт и прогноз партии имеют отдельные страницы.
- Обучение ML вынесено из запроса дашборда: выполните `python manage.py train_quality_model` вручную после накопления данных.
- Для доступа к защищённым операциям войдите через `/accounts/login/` или `/admin/`.

После установки выполните `python manage.py makemigrations quality`, `python manage.py migrate`, создайте суперпользователя и запустите сервер. Для локального тестирования задайте `DJANGO_DEBUG=True`.


### Статические файлы (CSS/JavaScript)

Файлы интерфейса находятся в `static/quality/`. В настройках проекта уже прописаны `STATICFILES_DIRS` и локальный режим `DEBUG=True` по умолчанию. Если запускаете проект локально через `runserver`, проверьте, что переменная окружения `DJANGO_DEBUG` не установлена в `False`. После изменения настроек перезапустите сервер.

Для production-сервера выполните `python manage.py collectstatic` и настройте веб-сервер на раздачу каталога `staticfiles/`; не используйте DEBUG=True в production.

Выход из системы отправляет POST-запрос с CSRF-токеном, поэтому ссылка выхода оформлена как форма.
