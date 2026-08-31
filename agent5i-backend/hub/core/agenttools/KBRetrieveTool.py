import logging
from typing import Any, List, Optional, Type

from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from knowledge_base.models import KnowledgeBase, KnowledgeBaseDocument
from knowledge_base.permissions import has_kb_access
from knowledge_base.services import search_kb

logger = logging.getLogger(__name__)


class KBRetrieveInput(BaseModel):
    """Input schema for retrieving semantically relevant chunks from a knowledge base."""

    query: str = Field(
        description=(
            "Natural-language retrieval query. Be specific about entities, dates, metrics, "
            "or conditions so semantic search can return high-signal chunks."
        )
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of chunks to return (1-20).",
    )
    kb_id: Optional[int] = Field(
        default=None,
        description=(
            "Optional knowledge base ID. If omitted, the tool uses the caller's personal "
            "knowledge base."
        ),
    )
    doc_id: Optional[int] = Field(
        default=None,
        description="Optional single document ID to restrict retrieval to one document.",
    )
    doc_ids: Optional[List[int]] = Field(
        default=None,
        description="Optional list of document IDs to restrict retrieval to a subset of documents.",
    )


class KBRetrieveTool(BaseTool):
    """Retrieve grounded context from the knowledge base for downstream reasoning."""

    name: str = "KBRetrieveTool"
    description: str = (
        "Retrieve the most relevant grounded chunks from the Knowledge Base using semantic + "
        "vector search. Use this tool before answering questions that depend on user documents, "
        "policies, procedures, contracts, or technical references. Supports scoping to an entire "
        "KB, one document, or selected documents. Returns chunk text with source metadata and "
        "ranking scores to enable citation-ready and hallucination-resistant responses."
    )
    args_schema: Type[BaseModel] = KBRetrieveInput
    user_id: Optional[str] = None

    def _resolve_user(self, **kwargs: Any) -> tuple[Optional[User], Optional[dict[str, Any]]]:
        uid_raw = kwargs.get("user_id") or self.user_id
        if not uid_raw:
            return None, {
                "success": False,
                "message": "user_id is required to retrieve knowledge base content.",
                "metainfo": {"error": "missing_user_id"},
            }

        try:
            uid = int(uid_raw)
        except (TypeError, ValueError):
            return None, {
                "success": False,
                "message": f"Invalid user_id: {uid_raw!r}",
                "metainfo": {"error": "invalid_user_id"},
            }

        try:
            return User.objects.get(id=uid), None
        except User.DoesNotExist:
            return None, {
                "success": False,
                "message": f"User not found for user_id={uid}",
                "metainfo": {"error": "user_not_found"},
            }

    def _resolve_kb(
        self,
        user: User,
        kb_id: Optional[int],
    ) -> tuple[Optional[KnowledgeBase], Optional[dict[str, Any]]]:
        if kb_id is not None:
            try:
                kb = KnowledgeBase.objects.get(id=kb_id)
            except KnowledgeBase.DoesNotExist:
                return None, {
                    "success": False,
                    "message": f"Knowledge base not found for kb_id={kb_id}",
                    "metainfo": {"error": "kb_not_found"},
                }

            if not has_kb_access(user, kb, "viewer"):
                return None, {
                    "success": False,
                    "message": "You do not have access to this knowledge base.",
                    "metainfo": {"error": "kb_access_denied"},
                }
            return kb, None

        kb, _ = KnowledgeBase.objects.get_or_create(
            owner=user,
            defaults={
                "name": f"{user.username}'s Knowledge Base",
                "description": "",
            },
        )
        return kb, None

    def _validate_document_scope(
        self,
        kb: KnowledgeBase,
        doc_id: Optional[int],
        doc_ids: Optional[List[int]],
    ) -> Optional[dict[str, Any]]:
        if doc_id is not None and doc_ids:
            return {
                "success": False,
                "message": "Provide either doc_id or doc_ids, not both.",
                "metainfo": {"error": "conflicting_document_filters"},
            }

        if doc_id is not None:
            exists = KnowledgeBaseDocument.objects.filter(id=doc_id, knowledge_base=kb).exists()
            if not exists:
                return {
                    "success": False,
                    "message": f"Document {doc_id} does not belong to knowledge base {kb.id}.",
                    "metainfo": {"error": "invalid_doc_id"},
                }

        if doc_ids:
            allowed_ids = set(
                KnowledgeBaseDocument.objects.filter(
                    knowledge_base=kb,
                    id__in=doc_ids,
                ).values_list("id", flat=True)
            )
            invalid_ids = [item for item in doc_ids if item not in allowed_ids]
            if invalid_ids:
                return {
                    "success": False,
                    "message": (
                        "Some document IDs are invalid for this knowledge base: "
                        f"{invalid_ids}"
                    ),
                    "metainfo": {"error": "invalid_doc_ids", "invalid_doc_ids": invalid_ids},
                }

        return None

    def _run(
        self,
        query: str,
        top_k: int = 5,
        kb_id: Optional[int] = None,
        doc_id: Optional[int] = None,
        doc_ids: Optional[List[int]] = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        user, user_error = self._resolve_user(**kwargs)
        if user_error:
            return user_error

        kb, kb_error = self._resolve_kb(user=user, kb_id=kb_id)
        if kb_error:
            return kb_error

        query = (query or "").strip()
        if not query:
            return {
                "success": False,
                "message": "query is required.",
                "metainfo": {"error": "missing_query"},
            }

        scope_error = self._validate_document_scope(kb=kb, doc_id=doc_id, doc_ids=doc_ids)
        if scope_error:
            return scope_error

        try:
            results = search_kb(
                kb_id=kb.id,
                query=query,
                top_k=top_k,
                doc_id=doc_id,
                doc_ids=doc_ids,
            )
            return {
                "success": True,
                "message": f"Retrieved {len(results)} chunk(s) from knowledge base {kb.id}.",
                "knowledge_base_id": kb.id,
                "query": query,
                "top_k": top_k,
                "doc_id": doc_id,
                "doc_ids": doc_ids or [],
                "results": results,
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                },
            }
        except Exception as exc:
            logger.exception("KBRetrieveTool failed")
            return {
                "success": False,
                "message": f"Knowledge base retrieval failed: {exc}",
                "metainfo": {"error": str(exc)},
            }

    async def _arun(
        self,
        query: str,
        top_k: int = 5,
        kb_id: Optional[int] = None,
        doc_id: Optional[int] = None,
        doc_ids: Optional[List[int]] = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        user, user_error = await sync_to_async(self._resolve_user)(**kwargs)
        if user_error:
            return user_error

        kb, kb_error = await sync_to_async(self._resolve_kb)(user=user, kb_id=kb_id)
        if kb_error:
            return kb_error

        query = (query or "").strip()
        if not query:
            return {
                "success": False,
                "message": "query is required.",
                "metainfo": {"error": "missing_query"},
            }

        scope_error = await sync_to_async(self._validate_document_scope)(
            kb=kb, doc_id=doc_id, doc_ids=doc_ids
        )
        if scope_error:
            return scope_error

        try:
            results = await sync_to_async(search_kb)(
                kb_id=kb.id,
                query=query,
                top_k=top_k,
                doc_id=doc_id,
                doc_ids=doc_ids,
            )
            return {
                "success": True,
                "message": f"Retrieved {len(results)} chunk(s) from knowledge base {kb.id}.",
                "knowledge_base_id": kb.id,
                "query": query,
                "top_k": top_k,
                "doc_id": doc_id,
                "doc_ids": doc_ids or [],
                "results": results,
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                },
            }
        except Exception as exc:
            logger.exception("KBRetrieveTool failed")
            return {
                "success": False,
                "message": f"Knowledge base retrieval failed: {exc}",
                "metainfo": {"error": str(exc)},
            }
