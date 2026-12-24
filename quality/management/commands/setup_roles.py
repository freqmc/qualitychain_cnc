from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from quality.models import Supplier, Component, Batch, Defect

ROLE_NAMES = ("Администратор", "Контролёр ОТК", "Оператор")
MODELS = (Supplier, Component, Batch, Defect)
LEGACY_GROUPS = ("Контролер ОТК", "Технолог", "Руководитель производства")

class Command(BaseCommand):
    help = "Создаёт три роли QualityChain CNC и назначает им разрешения."

    def handle(self, *args, **options):
        # Удаляем устаревшие группы, чтобы их права не расширяли новую модель доступа.
        Group.objects.filter(name__in=LEGACY_GROUPS).delete()
        all_permissions = []
        view_permissions = []
        for model in MODELS:
            content_type = ContentType.objects.get_for_model(model)
            model_permissions = list(Permission.objects.filter(content_type=content_type))
            all_permissions.extend(model_permissions)
            view_permissions.extend(p for p in model_permissions if p.codename.startswith("view_"))

        role_permissions = {
            "Администратор": all_permissions,
            "Контролёр ОТК": all_permissions,
            "Оператор": view_permissions,
        }
        for role_name in ROLE_NAMES:
            group, created = Group.objects.get_or_create(name=role_name)
            group.permissions.set(role_permissions[role_name])
            state = "создана" if created else "обновлена"
            self.stdout.write(self.style.SUCCESS(
                f"Роль «{role_name}»: {state}; разрешений: {len(role_permissions[role_name])}"
            ))
        self.stdout.write(self.style.SUCCESS(
            "Готово. Назначьте каждому пользователю ровно одну группу. "
            "Для роли «Администратор» дополнительно включите is_staff; "
            "для полного административного контроля используйте superuser."
        ))
