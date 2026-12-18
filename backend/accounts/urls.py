from django.urls import path
from .views import register, me, profile
urlpatterns = [path("register/", register), path("me/", me), path("profile/", profile)]
