from django.contrib import admin
from django.urls import path, include

from user_files.views import UserFilesView
from user_workspace.views import UserWorkspaceView

handler404 = 'config.views.handler404'
handler500 = 'config.views.handler500'

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/", include("agents.urls")),
    path('api/tools/', include('tools.urls')),
    path("api/knowledge_base/", include("knowledge_base.urls")),
    path("api/recipes/", include("recipes.urls")),
    path("api/administration/", include("administration.urls")),
    path("api/workflow-chat/", include("workflow_chat.urls")),
    path("api/platform-chat/", include("platform_chat.urls")),
    path("api/teams/", include("teams_bot.urls")),
    path("api/planner/", include("planner.urls")),
    # No trailing slash: POST multipart cannot follow APPEND_SLASH redirect
    path("api/user-files", UserFilesView.as_view()),
    path("api/user-files/", include("user_files.urls")),
    path("api/user-workspace", UserWorkspaceView.as_view()),
    path("api/user-workspace/", include("user_workspace.urls")),
]
