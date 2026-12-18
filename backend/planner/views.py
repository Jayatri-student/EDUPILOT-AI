from rest_framework import viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import AcademicTask
from .serializers import TaskSerializer
from accounts.models import get_daily_hours
from .services import analyse, build_plan


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer

    def get_queryset(self):  # users only ever see their own tasks
        return AcademicTask.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@api_view(["GET"])
def analysis(request):
    tasks = list(AcademicTask.objects.filter(user=request.user))
    dh = get_daily_hours(request.user)
    return Response({"analysis": analyse(tasks, daily_hours=dh), "plan": build_plan(tasks, daily_hours=dh)})
