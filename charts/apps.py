from django.apps import AppConfig


class ChartsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = __package__
    verbose_name = "Графики"
    label = "charts"
