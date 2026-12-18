import os, sys, threading
from django.apps import AppConfig


class StudyConfig(AppConfig):
    name = "study"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # runserver starts two processes; warm up only in the one that serves requests, and never during tests
        if "test" not in sys.argv and os.environ.get("RUN_MAIN") == "true":
            from .ocr import warm
            threading.Thread(target=warm, daemon=True).start()
