from django.urls import path
from .views import WorkflowChatView

urlpatterns = [
    path("", WorkflowChatView.as_view(), name="workflow-chat"),
]
