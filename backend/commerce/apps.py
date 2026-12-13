from django.apps import AppConfig


class CommerceConfig(AppConfig):
    name = "commerce"
    # Existing database tables, migrations and permissions use this label.
    label = "store"
