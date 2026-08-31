from django.urls import path
from .views import *

urlpatterns = [
    path("tools", ToolList.as_view(), name="tool-list"),
    path("agent_tools", AgentToolList.as_view(), name="agent-tool-list"),
    path('agent_tools/<int:pk>/manage', AgentToolManagementView.as_view(), name='agent-tool-manage'),
    path('staff/agent_tools', StaffAgentToolView.as_view(), name='staff-agent-tool-list'),
  
    path("mcp_tools", MCPToolList.as_view(), name="mcp-tool-list"),
    path('mcp_tools/<int:pk>/manage', MCPToolManagementView.as_view(), name='mcp-tool-manage'),
    path('staff/mcp_tools', StaffMCPToolView.as_view(), name='staff-mcp-tool-list'), 

    path('skills', SkillList.as_view(), name='skill-list'),

    path('custom_tools', CustomToolView.as_view(), name='custom-tool-list-create'),
    path('custom_tools/<int:pk>', CustomToolView.as_view(), name='custom-tool-detail'),
    path('tool_comments/<int:tool_id>', ToolCommentsView.as_view(), name='tool-comments'),
    path('staff/custom_tools', StaffCustomToolView.as_view(), name='staff-custom-tool-list'),
    
    path('generate_code', GenerateCodeView.as_view(), name='generate-code'),
    path('execute_code', ExecuteCodeView.as_view(), name='execute-code'),
    
    path('outlook/auth_url', GetOutlookAuthURLView.as_view(), name='get-outlook-auth-url'),
    path('outlook/oauth/callback', OutlookOAuthCallbackView.as_view(), name='outlook-oauth-callback'),
    path('connectors/status', ConnectorsStatusView.as_view(), name='outlook-connection-status'),

]
