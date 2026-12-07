from django.apps import AppConfig

class ControlPanelConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "store.controlpanel"
    label = "store_controlpanel"

    def ready(self):
        from . import bale
