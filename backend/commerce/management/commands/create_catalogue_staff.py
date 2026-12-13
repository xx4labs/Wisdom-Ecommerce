import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create a staff login with permission to view, add and edit products."

    @transaction.atomic
    def handle(self, *args, **options):
        username = os.environ.get("WISDOM_STAFF_USERNAME", "").strip()
        password = os.environ.get("WISDOM_STAFF_PASSWORD")
        if not username or not password:
            raise CommandError("Set WISDOM_STAFF_USERNAME and WISDOM_STAFF_PASSWORD in backend/.env.")

        user = get_user_model()(username=username, is_staff=True)
        try:
            validate_password(password, user)
            user.set_password(password)
            user.full_clean()
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        permissions = list(Permission.objects.filter(
            content_type__app_label="store", content_type__model="product",
            codename__in=("view_product", "add_product", "change_product"),
        ))
        if len(permissions) != 3:
            raise CommandError("Run Django migrations to create product permissions first.")
        user.save(force_insert=True)
        user.user_permissions.add(*permissions)
        self.stdout.write(self.style.SUCCESS(f"Created catalogue staff account {username}."))
