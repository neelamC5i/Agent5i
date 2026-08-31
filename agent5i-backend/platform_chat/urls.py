from django.urls import path
from .views import PlatformChatView, PlatformChatHistoryView, PlatformChatSessionsView

urlpatterns = [
    path("", PlatformChatView.as_view(), name="platform-chat"),
    path("history/", PlatformChatHistoryView.as_view(), name="platform-chat-history"),
    path("sessions/", PlatformChatSessionsView.as_view(), name="platform-chat-sessions"),
]
