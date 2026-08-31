from rest_framework.permissions import BasePermission

from administration.models import UserAccess


def check_user_execution_quota(user) -> str | None:
    """Return an error message if the user is over quota, else None."""
    if user is None or not getattr(user, "is_authenticated", False):
        return "Authentication required."

    if getattr(user, "is_superuser", False):
        return None

    try:
        user_access = UserAccess.objects.get(user=user)
    except UserAccess.DoesNotExist:
        return "User access is not configured. Please reach out to site admin."

    if user_access.executions_used >= user_access.max_executions:
        return "User execution limit is reached. Please reach out to site admin."
    if user_access.tokens_used >= user_access.max_tokens:
        return "User token limit is reached. Please reach out to site admin."
    return None


class ExecutionLimitPermission(BasePermission):

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        message = check_user_execution_quota(request.user)
        if message:
            self.message = message
            return False
        return True
