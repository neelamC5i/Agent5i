from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import *

urlpatterns = [
    path("agents", CategoryAgentList.as_view(), name="category-agent-list"),
    path("agents/execute/stream", ExecuteAgentStream.as_view(), name="agent-call-stream"),
    path("agents/execute", ExecuteAgent.as_view(), name="agent-call"),
    path("agents/try-me/upload/", TryMeFileUploadView.as_view(), name="try-me-file-upload"),
    path("agents/tab_details",TabDetails.as_view(),name="tab-details"),
    path("agents/tab_history",TabHistory.as_view(),name="tab-history"),
    path('folders', FolderView.as_view(), name='folders'),
    path('generate_recipe', GenerateRecipeView.as_view(), name='generate-recipe'),
    path('custom_agents', CustomAgentView.as_view(), name='custom-agent-list-create'),
    path('custom_agents/<int:pk>', CustomAgentView.as_view(), name='custom-agent-detail'),
    path('custom_agents/upload_image', CustomAgentImageView.as_view(), name='custom-agent-image-upload-url'),
    path('custom_agents/<int:agent_id>/export-to-azure/', ExportAgentToAzureView.as_view(), name='export-agent-to-azure'),
    path('custom_supervisor_agents', CustomSupervisorAgentView.as_view(), name='custom-supervisor-agent-list-create'),
    path('custom_supervisor_agents/<int:pk>', CustomSupervisorAgentView.as_view(), name='custom-supervisor-agent-detail'),
    path('custom_sequential_agents', CustomSequentialAgentView.as_view(), name='custom-sequential-agent-list-create'),
    path('custom_sequential_agents/<int:pk>', CustomSequentialAgentView.as_view(), name='custom-sequential-agent-detail'),
    path('hr_jd_list', SmartRecruitAPI.as_view(), name='hr-jd-list'),
    path('agent_comments/<int:agent_id>', AgentCommentsView.as_view(), name='agent-comments'),
    path('traces/', TraceListView.as_view(), name='trace-list'),
    path('traces/<str:trace_id>', TraceDetailView.as_view(), name='trace-detail'),
    path('staff/custom_agents', StaffCustomAgentView.as_view(), name='staff-custom-agent-list'),
    path('token/', TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path('token/refresh', TokenRefreshView.as_view(), name="token_refresh"),
]
