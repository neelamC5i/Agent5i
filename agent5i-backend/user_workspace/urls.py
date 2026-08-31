from django.urls import path

from .views import UserWorkspaceDownloadView, UserWorkspaceView

urlpatterns = [
    path("", UserWorkspaceView.as_view(), name="user-workspace"),
    path(
        "download/",
        UserWorkspaceDownloadView.as_view(),
        name="user-workspace-download",
    ),
]
