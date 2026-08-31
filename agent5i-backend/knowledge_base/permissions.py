from rest_framework.permissions import BasePermission

from .models import KnowledgeBaseGroupAccess, KnowledgeBaseUserAccess


ACCESS_HIERARCHY = {"viewer": 0, "editor": 1, "admin": 2}


def get_user_kb_access(user, kb) -> str | None:
    """
    Return the effective access level for a user on a KB, or None if no access.
    Owner always gets 'admin'. User-level grants take precedence; otherwise the
    highest group-level grant is used.
    """
    if kb.owner_id == user.id:
        return "admin"

    try:
        user_grant = KnowledgeBaseUserAccess.objects.get(knowledge_base=kb, user=user)
        return user_grant.access_level
    except KnowledgeBaseUserAccess.DoesNotExist:
        pass

    group_grants = KnowledgeBaseGroupAccess.objects.filter(
        knowledge_base=kb,
        group__in=user.groups.all(),
    ).values_list("access_level", flat=True)

    if group_grants:
        return max(group_grants, key=lambda lvl: ACCESS_HIERARCHY.get(lvl, -1))

    return None


def has_kb_access(user, kb, required_level: str) -> bool:
    effective = get_user_kb_access(user, kb)
    if effective is None:
        return False
    return ACCESS_HIERARCHY.get(effective, -1) >= ACCESS_HIERARCHY.get(required_level, 0)


class IsKBViewer(BasePermission):
    def has_object_permission(self, request, view, obj):
        return has_kb_access(request.user, obj, "viewer")


class IsKBEditor(BasePermission):
    def has_object_permission(self, request, view, obj):
        return has_kb_access(request.user, obj, "editor")


class IsKBAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        return has_kb_access(request.user, obj, "admin")
