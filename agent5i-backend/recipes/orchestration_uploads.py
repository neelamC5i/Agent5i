"""
Multipart orchestration: upload files to user blob storage and merge paths
into ``node_overrides`` (same behavior as ``UserFilesView`` / ``upload_user_file``).
"""

from __future__ import annotations

import copy

from azure.core.exceptions import AzureError
from django.http import JsonResponse

from user_files.azure_storage import AzureStorageNotConfigured, upload_user_file

from .workflow_overrides import (
    ORCHESTRATION_FILE_PLACEMENT_KEYS,
    merge_file_blob_into_node_overrides,
)


def process_orchestration_file_placements(request, user, payload):
    """
    Upload multipart files per ``payload["file_placements"]`` using the same
    storage as ``UserFilesView`` (``upload_user_file``), then merge each
    returned ``blob_name`` into a copy of ``payload["node_overrides"]``.

    Each placement must be an object with only these keys:

    - ``file_field`` (str): multipart form field name for the uploaded file.
    - ``input_param`` (str): workflow ``input_params`` name to set (e.g. ``file_path``).
    - ``step`` (int, optional) and/or ``node_id`` (str, optional): target node;
      at least one is required. Unknown keys on a placement yield HTTP 400.

    Returns ``(merged_node_overrides, None)`` on success, or ``(None, JsonResponse)``
    on error. If ``file_placements`` is absent or empty, returns a deep copy of
    ``node_overrides`` (possibly ``None``).
    """
    placements = payload.get("file_placements")
    if not placements:
        return copy.deepcopy(payload.get("node_overrides")), None

    if not isinstance(placements, list):
        return None, JsonResponse(
            {"error": "file_placements must be a list"},
            status=400,
        )

    nv = copy.deepcopy(payload.get("node_overrides"))
    if nv is None:
        nv = []
    if not isinstance(nv, list):
        return None, JsonResponse(
            {"error": "node_overrides must be a list when using file_placements"},
            status=400,
        )

    for i, placement in enumerate(placements):
        if not isinstance(placement, dict):
            return None, JsonResponse(
                {"error": f"file_placements[{i}] must be an object"},
                status=400,
            )
        unknown = set(placement.keys()) - ORCHESTRATION_FILE_PLACEMENT_KEYS
        if unknown:
            return None, JsonResponse(
                {
                    "error": (
                        f"file_placements[{i}] has unknown keys: "
                        f"{sorted(unknown)}"
                    ),
                },
                status=400,
            )

        file_field = placement.get("file_field")
        input_param = placement.get("input_param")
        step = placement.get("step")
        node_id = placement.get("node_id")

        if not file_field or not isinstance(file_field, str):
            return None, JsonResponse(
                {"error": f"file_placements[{i}].file_field is required"},
                status=400,
            )
        if not input_param or not isinstance(input_param, str):
            return None, JsonResponse(
                {"error": f"file_placements[{i}].input_param is required"},
                status=400,
            )
        if step is None and node_id is None:
            return None, JsonResponse(
                {
                    "error": (
                        f"file_placements[{i}] requires 'step' and/or "
                        f"'node_id'"
                    ),
                },
                status=400,
            )

        uploaded = request.FILES.get(file_field)
        if not uploaded:
            return None, JsonResponse(
                {
                    "error": (
                        f"Missing multipart file field {file_field!r} "
                        f"(file_placements[{i}])"
                    ),
                },
                status=400,
            )

        try:
            result = upload_user_file(user.pk, uploaded, uploaded.name)
        except AzureStorageNotConfigured:
            return None, JsonResponse(
                {"error": "File storage is not configured"},
                status=503,
            )
        except ValueError as e:
            return None, JsonResponse({"error": str(e)}, status=400)
        except AzureError:
            return None, JsonResponse(
                {"error": "Could not upload file to storage"},
                status=502,
            )

        blob_name = result.get("blob_name")
        if not blob_name:
            return None, JsonResponse(
                {"error": "Upload did not return blob_name"},
                status=502,
            )

        try:
            nv = merge_file_blob_into_node_overrides(
                nv,
                step=step,
                node_id=node_id,
                input_param=input_param,
                blob_name=blob_name,
            )
        except ValueError as e:
            return None, JsonResponse({"error": str(e)}, status=400)

    return nv, None
