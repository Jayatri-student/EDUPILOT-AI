from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import TaskViewSet, analysis

router = DefaultRouter()
router.register("tasks", TaskViewSet, basename="task")
urlpatterns = [path("analysis/", analysis)] + router.urls
