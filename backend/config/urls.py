from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/auth/login/", TokenObtainPairView.as_view()),
    path("api/planner/", include("planner.urls")),
    path("api/study/", include("study.urls")),
    path("api/chat/", include("chatbot.urls")),
]
