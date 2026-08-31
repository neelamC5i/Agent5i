import logging
import mimetypes
import os

from django.http import FileResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .storage import delete_workspace_file, list_workspace, resolve_workspace_path

logger = logging.getLogger(__name__)


class UserWorkspaceView(APIView):
    """
    Files on the app server under ``static/users/{user_id}/`` (Try Me uploads,
    agent outputs, MCP file tools).

    **Authentication:** JWT (``Authorization: Bearer <access_token>``).

    **GET /** — List files and subfolders

    Optional query ``path`` — subdirectory relative to the user root (e.g. ``reports``).

    Response ``200``::

        {
            "path": "",
            "files": [
                {
                    "name": "report.csv",
                    "relative_path": "report.csv",
                    "size": 1024,
                    "last_modified": "2025-01-15T12:00:00+00:00"
                }
            ],
            "directories": [{"name": "exports", "relative_path": "exports"}]
        }

    **DELETE /** — Remove one file

    JSON body ``{"relative_path": "<path from list>"}``. Response ``204`` on success.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        subpath = request.query_params.get("path", "")
        try:
            payload = list_workspace(request.user.id, subpath)
        except FileNotFoundError:
            return Response({"error": "Folder not found"}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)

    def delete(self, request):
        relative_path = request.data.get("relative_path")
        if not relative_path or not isinstance(relative_path, str):
            return Response(
                {"error": "JSON body must include string 'relative_path'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            delete_workspace_file(request.user.id, relative_path.strip())
        except FileNotFoundError:
            return Response({"error": "File not found"}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except OSError:
            logger.exception("Failed to delete workspace file for user %s", request.user.id)
            return Response(
                {"error": "Could not delete file"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserWorkspaceDownloadView(APIView):
    """Stream a single workspace file. Query param ``path`` = relative_path from list."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        relative_path = request.query_params.get("path", "")
        if not relative_path or not str(relative_path).strip():
            return Response(
                {"error": "Query parameter 'path' is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            target = resolve_workspace_path(request.user.id, relative_path.strip())
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        if not target.exists() or not target.is_file():
            return Response({"error": "File not found"}, status=status.HTTP_404_NOT_FOUND)

        content_type, _ = mimetypes.guess_type(target.name)
        if not content_type:
            content_type = "application/octet-stream"

        response = FileResponse(
            open(target, "rb"),
            as_attachment=True,
            filename=os.path.basename(target.name),
            content_type=content_type,
        )
        return response
