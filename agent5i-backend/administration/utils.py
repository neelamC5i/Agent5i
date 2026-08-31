import asyncio
import concurrent.futures

from django.contrib.auth.models import Group, User

from administration.models import ModelAccessRestriction


def _check_model_access_sync(user, model_id: str) -> bool:
    """
    Synchronous implementation of the model access check.

    - If there is no ModelAccessRestriction for model_id, access is allowed.
    - If a restriction exists, the user must either:
      - be explicitly listed in allowed_users, or
      - belong to at least one group in allowed_groups.

    ``user`` can be a User instance or an integer user ID.
    """
    if not model_id:
        return True

    restriction = ModelAccessRestriction.objects.filter(model_id=model_id).first()
    if restriction is None:
        return True

    if user is None:
        return False

    # Normalise to an integer user ID
    user_id = user.id if hasattr(user, "id") else user

    if restriction.allowed_users.filter(id=user_id).exists():
        return True

    user_group_ids = list(
        Group.objects.filter(user=user_id).values_list("id", flat=True)
    )
    if user_group_ids and restriction.allowed_groups.filter(id__in=user_group_ids).exists():
        return True

    return False


def check_model_access(user, model_id: str) -> bool:
    """
    Return True if the given user can access the given model.

    Safe to call from both sync and async contexts. In async, the
    database work is executed in a thread pool to avoid Django's
    SynchronousOnlyOperation error.
    """
    # Detect async context
    try:
        asyncio.get_running_loop()
        in_async = True
    except RuntimeError:
        in_async = False

    if not in_async:
        return _check_model_access_sync(user, model_id)

    # Async context: run the sync DB logic in a thread pool
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(_check_model_access_sync, user, model_id)
        return future.result()

