from django.urls import path

from teams_bot.views import TeamsMessagingView

urlpatterns = [
    path("messages", TeamsMessagingView.as_view(), name="teams-messages"),
]
