"""Create a Recipe (Orchestrator workflow) from a mapped workflow dict.

Reuses recipes.serializers.CreateRecipeSerializer directly - the same
persistence/validation unit RecipeView.post uses - rather than duplicating
Recipe-creation logic in the planner app. Only the serializer is reused, not
the whole RecipeView APIView, since that view bakes in HTTP-request-shaped
concerns (folder lookup via get_object_or_404, Prefect-deployment-sync on
update) that do not apply to this programmatic, create-only call.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def create_recipe_from_workflow(
    *,
    user,
    name: str,
    description: str = "",
    workflow: Dict[str, Any],
    folder_name: Optional[str] = None,
):
    from recipes.models import Folder
    from recipes.serializers import CreateRecipeSerializer

    folder_obj = Folder.objects.filter(name=folder_name).first() if folder_name else None
    if folder_name and folder_obj is None:
        logger.warning(
            "orchestrator_recipe_folder_not_found user_id=%s folder_name=%s",
            user.id, folder_name,
        )

    data: Dict[str, Any] = {
        "name": name,
        "description": description,
        "workflow": workflow,
        "execution_method": "manual",
    }

    serializer = CreateRecipeSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    logger.info(
        "orchestrator_recipe_create_started user_id=%s workflow_node_count=%d workflow_edge_count=%d has_folder=%s",
        user.id, len(workflow.get("nodes") or []), len(workflow.get("edges") or []),
        folder_obj is not None,
    )
    recipe = serializer.save(author=user, folder=folder_obj)
    logger.info(
        "orchestrator_recipe_create_completed user_id=%s recipe_id=%s",
        user.id, recipe.id,
    )
    return recipe
