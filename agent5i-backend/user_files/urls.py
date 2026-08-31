from django.urls import path

from .views import UserFilesView

urlpatterns = [
    path("", UserFilesView.as_view(), name="user-files"),
]
