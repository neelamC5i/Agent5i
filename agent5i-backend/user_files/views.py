import logging

from azure.core.exceptions import AzureError, ResourceNotFoundError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .azure_storage import (
    AzureStorageNotConfigured,
    delete_user_blob,
    list_user_files,
    safe_blob_filename,
    upload_user_file,
)

logger = logging.getLogger(__name__)


class UserFilesView(APIView):
    """
    User-owned files in Azure Blob Storage under ``users/{user_id}/``.

    **Authentication:** JWT (``Authorization: Bearer <access_token>``).

    ---

    **GET /** — List files

    Response ``200``::

        {
            "files": [
                {
                    "blob_name": "users/123/report.pdf",
                    "name": "report.pdf",
                    "size": 1024,
                    "last_modified": "2025-01-15T12:00:00+00:00",
                    "download_url": "https://....blob.core.windows.net/..."
                }
            ]
        }

    ``download_url`` is a time-limited SAS URL (see
    ``USER_FILES_SIGNED_URL_EXPIRATION_MINUTES`` in settings). Omitted if URL
    generation fails.

    ---

    **POST /** — Upload one file

    Request: ``multipart/form-data`` with field ``file``.

    Response ``201``::

        {
            "blob_name": "users/123/report.pdf",
            "name": "report.pdf",
            "size": 1024,
            "content_type": "application/pdf"
        }

    Response ``400`` if ``file`` is missing or filename is invalid.

    ---

    **DELETE /** — Remove one blob

    Request: JSON body ``{"blob_name": "<exact name from list>"}``.

    Response ``204`` on success.

    Response ``403`` if ``blob_name`` is not under ``users/{your_user_id}/``.

    Response ``404`` if the blob does not exist.

    Response ``400`` if ``blob_name`` is missing or body is invalid JSON.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            files = list_user_files(request.user.id)
        except AzureStorageNotConfigured:
            return Response(
                {"error": "File storage is not configured"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AzureError:
            return Response(
                {"error": "Could not list files from storage"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response({"files": files})

    def post(self, request):
        if "file" not in request.FILES:
            return Response(
                {"error": "Missing multipart field 'file'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        uploaded = request.FILES["file"]
        try:
            safe_blob_filename(uploaded.name)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            result = upload_user_file(request.user.id, uploaded, uploaded.name)
        except AzureStorageNotConfigured:
            return Response(
                {"error": "File storage is not configured"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except AzureError:
            return Response(
                {"error": "Could not upload file to storage"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(result, status=status.HTTP_201_CREATED)

    def delete(self, request):
        blob_name = request.data.get("blob_name")
        if not blob_name or not isinstance(blob_name, str):
            return Response(
                {"error": "JSON body must include string 'blob_name'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            delete_user_blob(request.user.id, blob_name.strip())
        except PermissionError:
            return Response(
                {"error": "You cannot delete this file"},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ResourceNotFoundError:
            return Response(
                {"error": "File not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except AzureStorageNotConfigured:
            return Response(
                {"error": "File storage is not configured"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AzureError:
            return Response(
                {"error": "Could not delete file from storage"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
