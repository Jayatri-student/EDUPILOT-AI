from django.urls import path
from .views import conversations, conversation_detail, send
urlpatterns = [path("send/", send), path("conversations/", conversations), path("conversations/<int:pk>/", conversation_detail)]
