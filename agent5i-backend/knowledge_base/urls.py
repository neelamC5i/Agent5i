from django.urls import path

from .views import (
    KnowledgeBaseDocumentDetailView,
    KnowledgeBaseDocumentListCreateView,
    KnowledgeBaseDocumentSearchView,
    KnowledgeBaseGroupPermissionDetailView,
    KnowledgeBaseGroupPermissionView,
    KnowledgeBaseIndexInitView,
    KnowledgeBaseMultiDocumentSearchView,
    KnowledgeBasePermissionsView,
    KnowledgeBaseSearchView,
    KnowledgeBaseUserPermissionDetailView,
    KnowledgeBaseUserPermissionView,
)

urlpatterns = [
    path("index/init", KnowledgeBaseIndexInitView.as_view(), name="knowledge-base-index-init"),
    path("documents/", KnowledgeBaseDocumentListCreateView.as_view(), name="knowledge-base-document-list-create"),
    path("documents/<int:doc_id>/", KnowledgeBaseDocumentDetailView.as_view(), name="knowledge-base-document-detail"),
    path("documents/<int:doc_id>/search/", KnowledgeBaseDocumentSearchView.as_view(), name="knowledge-base-document-search"),
    path("documents/search/", KnowledgeBaseMultiDocumentSearchView.as_view(), name="knowledge-base-multi-document-search"),
    path("search/", KnowledgeBaseSearchView.as_view(), name="knowledge-base-search"),
    path("permissions/", KnowledgeBasePermissionsView.as_view(), name="knowledge-base-permissions"),
    path("permissions/users/", KnowledgeBaseUserPermissionView.as_view(), name="knowledge-base-user-permissions"),
    path("permissions/users/<int:user_id>/", KnowledgeBaseUserPermissionDetailView.as_view(), name="knowledge-base-user-permission-detail"),
    path("permissions/groups/", KnowledgeBaseGroupPermissionView.as_view(), name="knowledge-base-group-permissions"),
    path("permissions/groups/<int:group_id>/", KnowledgeBaseGroupPermissionDetailView.as_view(), name="knowledge-base-group-permission-detail"),
]
