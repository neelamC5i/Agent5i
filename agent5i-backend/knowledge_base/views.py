from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth.models import Group, User

from .models import (
    KnowledgeBase,
    KnowledgeBaseDocument,
    KnowledgeBaseGroupAccess,
    KnowledgeBaseUserAccess,
)
from .permissions import ACCESS_HIERARCHY, get_user_kb_access, has_kb_access
from .services import (
    create_search_index,
    delete_document_chunks,
    delete_kb_chunks,
    search_kb,
    upload_and_index,
)


def get_or_create_user_kb(user):
    """Get the user's KB, or auto-create one if it doesn't exist."""
    kb, _ = KnowledgeBase.objects.get_or_create(
        owner=user,
        defaults={"name": f"{user.username}'s Knowledge Base", "description": ""},
    )
    return kb


class KnowledgeBaseDocumentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kb = get_or_create_user_kb(request.user)
        documents = kb.documents.all().order_by("-created_at")

        data = []
        for doc in documents:
            data.append(
                {
                    "id": doc.id,
                    "knowledge_base_id": doc.knowledge_base_id,
                    "filename": doc.filename,
                    "blob_url": doc.blob_url,
                    "chunk_count": doc.chunk_count,
                    "status": doc.status,
                    "indexed_at": doc.indexed_at,
                    "error_message": doc.error_message,
                    "created_at": doc.created_at,
                    "updated_at": doc.updated_at,
                }
            )
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request):
        kb = get_or_create_user_kb(request.user)
        uploaded_file = request.FILES.get("file")

        if not uploaded_file:
            return Response(
                {"error": "file is required (multipart/form-data)"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document = KnowledgeBaseDocument.objects.create(
            knowledge_base=kb,
            uploaded_by=request.user,
            filename=uploaded_file.name,
            status="pending",
        )

        try:
            upload_and_index(
                kb_id=kb.id,
                doc_id=document.id,
                uploaded_file=uploaded_file,
                user_id=request.user.id,
            )
            document.refresh_from_db()
        except Exception as exc:
            document.refresh_from_db()
            return Response(
                {
                    "id": document.id,
                    "status": document.status,
                    "error": str(exc),
                    "error_message": document.error_message,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {
                "id": document.id,
                "knowledge_base_id": document.knowledge_base_id,
                "filename": document.filename,
                "blob_url": document.blob_url,
                "chunk_count": document.chunk_count,
                "status": document.status,
                "indexed_at": document.indexed_at,
                "error_message": document.error_message,
                "created_at": document.created_at,
                "updated_at": document.updated_at,
            },
            status=status.HTTP_201_CREATED,
        )


class KnowledgeBaseDocumentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, doc_id: int):
        document = get_object_or_404(
            KnowledgeBaseDocument.objects.select_related("knowledge_base"),
            id=doc_id,
            knowledge_base__owner=request.user,
        )

        delete_document_chunks(document.id)
        document.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class KnowledgeBaseSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        kb = get_or_create_user_kb(request.user)
        query = (request.data.get("query") or "").strip()
        top_k = request.data.get("top_k", 5)

        if not query:
            return Response(
                {"error": "query is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            return Response(
                {"error": "top_k must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = search_kb(kb_id=kb.id, query=query, top_k=top_k)
        return Response(
            {
                "knowledge_base_id": kb.id,
                "query": query,
                "top_k": top_k,
                "results": results,
            },
            status=status.HTTP_200_OK,
        )


class KnowledgeBaseDocumentSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, doc_id: int):
        kb = get_or_create_user_kb(request.user)
        document = get_object_or_404(
            KnowledgeBaseDocument,
            id=doc_id,
            knowledge_base=kb,
        )
        query = (request.data.get("query") or "").strip()
        top_k = request.data.get("top_k", 5)

        if not query:
            return Response(
                {"error": "query is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            return Response(
                {"error": "top_k must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        filtered_results = search_kb(
            kb_id=kb.id,
            query=query,
            top_k=top_k,
            doc_id=document.id,
        )

        return Response(
            {
                "knowledge_base_id": kb.id,
                "document_id": doc_id,
                "query": query,
                "top_k": top_k,
                "results": filtered_results,
            },
            status=status.HTTP_200_OK,
        )


class KnowledgeBaseMultiDocumentSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        kb = get_or_create_user_kb(request.user)
        query = (request.data.get("query") or "").strip()
        top_k = request.data.get("top_k", 5)
        raw_doc_ids = request.data.get("doc_ids", [])

        if not query:
            return Response(
                {"error": "query is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(raw_doc_ids, list) or not raw_doc_ids:
            return Response(
                {"error": "doc_ids must be a non-empty list of integers"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)
            doc_ids = [int(doc_id) for doc_id in raw_doc_ids]
        except (TypeError, ValueError):
            return Response(
                {"error": "top_k and doc_ids must be integers"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        allowed_doc_ids = set(
            KnowledgeBaseDocument.objects.filter(
                knowledge_base=kb,
                id__in=doc_ids,
            ).values_list("id", flat=True)
        )
        missing_doc_ids = [doc_id for doc_id in doc_ids if doc_id not in allowed_doc_ids]
        if missing_doc_ids:
            return Response(
                {
                    "error": "Some document IDs are invalid for this knowledge base",
                    "invalid_doc_ids": missing_doc_ids,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = search_kb(
            kb_id=kb.id,
            query=query,
            top_k=top_k,
            doc_ids=doc_ids,
        )

        return Response(
            {
                "knowledge_base_id": kb.id,
                "doc_ids": doc_ids,
                "query": query,
                "top_k": top_k,
                "results": results,
            },
            status=status.HTTP_200_OK,
        )


class KnowledgeBaseIndexInitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff users can initialize index"},
                status=status.HTTP_403_FORBIDDEN,
            )

        create_search_index()
        return Response(
            {"message": "Knowledge base search index created/updated"},
            status=status.HTTP_200_OK,
        )


class KnowledgeBasePermissionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kb = get_or_create_user_kb(request.user)

        user_grants = KnowledgeBaseUserAccess.objects.filter(knowledge_base=kb).select_related("user", "granted_by")
        group_grants = KnowledgeBaseGroupAccess.objects.filter(knowledge_base=kb).select_related("group", "granted_by")

        return Response(
            {
                "knowledge_base_id": kb.id,
                "owner": {
                    "user_id": kb.owner_id,
                    "username": kb.owner.username,
                    "access_level": "admin",
                },
                "user_grants": [
                    {
                        "user_id": grant.user_id,
                        "username": grant.user.username,
                        "access_level": grant.access_level,
                        "granted_by": grant.granted_by_id,
                        "granted_at": grant.granted_at,
                    }
                    for grant in user_grants
                ],
                "group_grants": [
                    {
                        "group_id": grant.group_id,
                        "group_name": grant.group.name,
                        "access_level": grant.access_level,
                        "granted_by": grant.granted_by_id,
                        "granted_at": grant.granted_at,
                    }
                    for grant in group_grants
                ],
            },
            status=status.HTTP_200_OK,
        )


class KnowledgeBaseUserPermissionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        kb = get_or_create_user_kb(request.user)

        user_id = request.data.get("user_id")
        access_level = (request.data.get("access_level") or "").strip().lower()
        if access_level not in ACCESS_HIERARCHY:
            return Response(
                {"error": "access_level must be one of viewer|editor|admin"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return Response(
                {"error": "user_id must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_user = get_object_or_404(User, id=user_id)

        if target_user.id == kb.owner_id:
            return Response(
                {"error": "Owner access cannot be modified via permission endpoints"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        granter_level = get_user_kb_access(request.user, kb)
        if granter_level is None or ACCESS_HIERARCHY[access_level] > ACCESS_HIERARCHY.get(granter_level, -1):
            return Response(
                {"error": "You cannot grant higher access than your own"},
                status=status.HTTP_403_FORBIDDEN,
            )

        grant, created = KnowledgeBaseUserAccess.objects.update_or_create(
            knowledge_base=kb,
            user=target_user,
            defaults={
                "access_level": access_level,
                "granted_by": request.user,
            },
        )

        return Response(
            {
                "knowledge_base_id": kb.id,
                "user_id": grant.user_id,
                "access_level": grant.access_level,
                "created": created,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class KnowledgeBaseUserPermissionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, user_id: int):
        kb = get_or_create_user_kb(request.user)

        if user_id == kb.owner_id:
            return Response(
                {"error": "Owner access cannot be modified via permission endpoints"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        access_level = (request.data.get("access_level") or "").strip().lower()
        if access_level not in ACCESS_HIERARCHY:
            return Response(
                {"error": "access_level must be one of viewer|editor|admin"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        granter_level = get_user_kb_access(request.user, kb)
        if granter_level is None or ACCESS_HIERARCHY[access_level] > ACCESS_HIERARCHY.get(granter_level, -1):
            return Response(
                {"error": "You cannot grant higher access than your own"},
                status=status.HTTP_403_FORBIDDEN,
            )

        grant = get_object_or_404(KnowledgeBaseUserAccess, knowledge_base=kb, user_id=user_id)
        grant.access_level = access_level
        grant.granted_by = request.user
        grant.save(update_fields=["access_level", "granted_by"])

        return Response(
            {
                "knowledge_base_id": kb.id,
                "user_id": grant.user_id,
                "access_level": grant.access_level,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, user_id: int):
        kb = get_or_create_user_kb(request.user)

        if user_id == kb.owner_id:
            return Response(
                {"error": "Owner access cannot be modified via permission endpoints"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        grant = get_object_or_404(KnowledgeBaseUserAccess, knowledge_base=kb, user_id=user_id)
        grant.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class KnowledgeBaseGroupPermissionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        kb = get_or_create_user_kb(request.user)

        group_id = request.data.get("group_id")
        access_level = (request.data.get("access_level") or "").strip().lower()
        if access_level not in ACCESS_HIERARCHY:
            return Response(
                {"error": "access_level must be one of viewer|editor|admin"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            group_id = int(group_id)
        except (TypeError, ValueError):
            return Response(
                {"error": "group_id must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        granter_level = get_user_kb_access(request.user, kb)
        if granter_level is None or ACCESS_HIERARCHY[access_level] > ACCESS_HIERARCHY.get(granter_level, -1):
            return Response(
                {"error": "You cannot grant higher access than your own"},
                status=status.HTTP_403_FORBIDDEN,
            )

        target_group = get_object_or_404(Group, id=group_id)
        grant, created = KnowledgeBaseGroupAccess.objects.update_or_create(
            knowledge_base=kb,
            group=target_group,
            defaults={
                "access_level": access_level,
                "granted_by": request.user,
            },
        )

        return Response(
            {
                "knowledge_base_id": kb.id,
                "group_id": grant.group_id,
                "access_level": grant.access_level,
                "created": created,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class KnowledgeBaseGroupPermissionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, group_id: int):
        kb = get_or_create_user_kb(request.user)

        access_level = (request.data.get("access_level") or "").strip().lower()
        if access_level not in ACCESS_HIERARCHY:
            return Response(
                {"error": "access_level must be one of viewer|editor|admin"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        granter_level = get_user_kb_access(request.user, kb)
        if granter_level is None or ACCESS_HIERARCHY[access_level] > ACCESS_HIERARCHY.get(granter_level, -1):
            return Response(
                {"error": "You cannot grant higher access than your own"},
                status=status.HTTP_403_FORBIDDEN,
            )

        grant = get_object_or_404(KnowledgeBaseGroupAccess, knowledge_base=kb, group_id=group_id)
        grant.access_level = access_level
        grant.granted_by = request.user
        grant.save(update_fields=["access_level", "granted_by"])

        return Response(
            {
                "knowledge_base_id": kb.id,
                "group_id": grant.group_id,
                "access_level": grant.access_level,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, group_id: int):
        kb = get_or_create_user_kb(request.user)

        grant = get_object_or_404(KnowledgeBaseGroupAccess, knowledge_base=kb, group_id=group_id)
        grant.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
