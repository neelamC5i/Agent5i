import hashlib
import os
import time
from datetime import datetime, timezone
from typing import Any

from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import HttpResponseError
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SearchableField,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from azure.search.documents.models import VectorizedQuery
from django.conf import settings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import AzureOpenAI, RateLimitError

from hub.core.skills.document_processing.extract_text import extract_text
from user_files.azure_storage import (
    download_knowledge_base_file_to_local,
    upload_user_file,
)

from .models import KnowledgeBaseDocument


MAX_INDEX_DOCS_PER_BATCH = 500
MAX_RETRY_ATTEMPTS = 5


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _search_index_name() -> str:
    return getattr(settings, "KNOWLEDGE_BASE_SEARCH_INDEX", "agent5i-kb")


def _search_api_key() -> str:
    return os.getenv("AZURE_SEARCH_KEY") or _required_env("AZURE_SEARCH_API_KEY")


def _embedding_dimensions() -> int:
    # Keep index vector dims aligned with embedding deployment output.
    return int(os.getenv("AZURE_EMBEDDING_DIMENSIONS", "1536"))


def _embedding_deployment() -> str:
    return _required_env("AZURE_EMBEDDING_DEPLOYEMENT") if os.getenv("AZURE_EMBEDDING_DEPLOYEMENT") else _required_env("AZURE_EMBEDDING_DEPLOYMENT")


def _embedding_api_key() -> str:
    return os.getenv("AZURE_EMBEDDING_API_KEY") or _required_env("AZURE_OPENAI_API_KEY")


def _get_index_client() -> SearchIndexClient:
    return SearchIndexClient(
        endpoint=_required_env("AZURE_SEARCH_ENDPOINT"),
        credential=AzureKeyCredential(_search_api_key()),
    )


def _get_search_client() -> SearchClient:
    return SearchClient(
        endpoint=_required_env("AZURE_SEARCH_ENDPOINT"),
        index_name=_search_index_name(),
        credential=AzureKeyCredential(_search_api_key()),
    )


def _get_embedding_client() -> AzureOpenAI:
    return AzureOpenAI(
        api_key=_embedding_api_key(),
        azure_endpoint=_required_env("AZURE_EMBEDDING_ENDPOINT"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
    )


def create_search_index() -> None:
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")],
        profiles=[
            VectorSearchProfile(
                name="vector-profile",
                algorithm_configuration_name="hnsw-config",
            )
        ],
    )

    semantic_search = SemanticSearch(
        configurations=[
            SemanticConfiguration(
                name="default",
                prioritized_fields=SemanticPrioritizedFields(
                    content_fields=[SemanticField(field_name="content")]
                ),
            )
        ]
    )

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SimpleField(name="knowledge_base_id", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="document_id", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="user_id", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True),
        SimpleField(name="source", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="chunk_id", type=SearchFieldDataType.String, filterable=True),
        SearchField(
            name="text_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=_embedding_dimensions(),
            vector_search_profile_name="vector-profile",
        ),
    ]

    index = SearchIndex(
        name=_search_index_name(),
        fields=fields,
        vector_search=vector_search,
        semantic_search=semantic_search,
    )
    _get_index_client().create_or_update_index(index)


def _embed_texts(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    if not texts:
        return []

    client = _get_embedding_client()
    deployment = _embedding_deployment()
    embeddings: list[list[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        retries = 0
        while True:
            try:
                response = client.embeddings.create(input=batch, model=deployment)
                embeddings.extend([item.embedding for item in response.data])
                break
            except RateLimitError:
                retries += 1
                if retries > 5:
                    raise
                time.sleep(2**retries)

    return embeddings


def _upload_documents_in_batches(search_client: SearchClient, documents: list[dict[str, Any]]) -> None:
    for start in range(0, len(documents), MAX_INDEX_DOCS_PER_BATCH):
        batch = documents[start : start + MAX_INDEX_DOCS_PER_BATCH]
        retries = 0
        while True:
            try:
                results = search_client.upload_documents(documents=batch)
                failed = [r for r in results if not getattr(r, "succeeded", False)]
                if failed:
                    raise ValueError(f"Azure Search upload failed for {len(failed)} chunks")
                break
            except HttpResponseError as exc:
                retries += 1
                # Azure guidance: retry on transient load/conflict failures.
                if retries > MAX_RETRY_ATTEMPTS or exc.status_code not in {409, 422, 503}:
                    raise
                time.sleep(2**retries)


def _delete_stale_document_chunks(doc_id: int, keep_chunk_count: int) -> None:
    search_client = _get_search_client()
    while True:
        results = list(
            search_client.search(
                search_text="*",
                filter=f"document_id eq '{doc_id}' and chunk_index ge {keep_chunk_count}",
                select=["id"],
                top=1000,
            )
        )
        if not results:
            break
        search_client.delete_documents(documents=[{"id": item["id"]} for item in results])
        if len(results) < 1000:
            break


def upload_and_index(kb_id: int, doc_id: int, uploaded_file, user_id: int) -> None:
    doc = KnowledgeBaseDocument.objects.select_related("knowledge_base").get(id=doc_id)

    try:
        if str(doc.knowledge_base_id) != str(kb_id):
            raise ValueError("Document does not belong to the provided knowledge base")

        filename = uploaded_file.name
        upload_meta = upload_user_file(user_id, uploaded_file, filename)
        blob_name = upload_meta.get("blob_name", "")

        download_meta = download_knowledge_base_file_to_local(user_id, filename)
        local_path = download_meta.get("file_path")
        if not local_path:
            raise ValueError("Failed to download uploaded file for indexing")

        extracted = extract_text(local_path)
        if extracted.get("error"):
            raise ValueError(extracted["error"])

        text = (extracted.get("text") or "").strip()
        if not text:
            raise ValueError("No extractable text found in the uploaded document")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        chunks = [chunk.strip() for chunk in splitter.split_text(text) if chunk.strip()]
        if not chunks:
            raise ValueError("Document produced no chunks for indexing")

        vectors = _embed_texts(chunks)
        search_client = _get_search_client()

        documents = []
        for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
            chunk_id = hashlib.sha1(f"{doc_id}-{idx}".encode("utf-8")).hexdigest()
            documents.append(
                {
                    "id": f"{doc_id}-{idx}",
                    "content": chunk,
                    "knowledge_base_id": str(kb_id),
                    "document_id": str(doc_id),
                    "user_id": str(user_id),
                    "chunk_index": idx,
                    "source": filename,
                    "chunk_id": chunk_id,
                    "text_vector": vector,
                }
            )

        # Upload first, then prune stale chunks to avoid data loss on partial failures.
        _upload_documents_in_batches(search_client, documents)
        _delete_stale_document_chunks(doc_id, len(chunks))

        doc.status = "indexed"
        doc.chunk_count = len(chunks)
        doc.indexed_at = datetime.now(timezone.utc)
        doc.blob_url = blob_name
        doc.error_message = ""
        doc.save(update_fields=["status", "chunk_count", "indexed_at", "blob_url", "error_message", "updated_at"])
    except Exception as exc:
        doc.status = "failed"
        doc.error_message = str(exc)
        doc.save(update_fields=["status", "error_message", "updated_at"])
        raise


def delete_document_chunks(doc_id: int) -> None:
    search_client = _get_search_client()
    while True:
        results = list(
            search_client.search(
                search_text="*",
                filter=f"document_id eq '{doc_id}'",
                select=["id"],
                top=1000,
            )
        )
        if not results:
            break
        search_client.delete_documents(documents=[{"id": item["id"]} for item in results])
        if len(results) < 1000:
            break


def delete_kb_chunks(kb_id: int) -> None:
    search_client = _get_search_client()
    while True:
        results = list(
            search_client.search(
                search_text="*",
                filter=f"knowledge_base_id eq '{kb_id}'",
                select=["id"],
                top=1000,
            )
        )
        if not results:
            break
        search_client.delete_documents(documents=[{"id": item["id"]} for item in results])
        if len(results) < 1000:
            break


def delete_user_chunks(user_id: int) -> None:
    search_client = _get_search_client()
    while True:
        results = list(
            search_client.search(
                search_text="*",
                filter=f"user_id eq '{user_id}'",
                select=["id"],
                top=1000,
            )
        )
        if not results:
            break
        search_client.delete_documents(documents=[{"id": item["id"]} for item in results])
        if len(results) < 1000:
            break


def search_kb(
    kb_id: int,
    query: str,
    top_k: int = 5,
    doc_id: int | None = None,
    doc_ids: list[int] | None = None,
) -> list[dict[str, Any]]:
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return []
    top_k = max(1, top_k)

    query_vector = _embed_texts([cleaned_query])[0]
    vector_query = VectorizedQuery(
        vector=query_vector,
        fields="text_vector",
        k_nearest_neighbors=max(top_k, 10),
    )

    search_filter = f"knowledge_base_id eq '{kb_id}'"
    if doc_id is not None:
        search_filter += f" and document_id eq '{doc_id}'"
    elif doc_ids:
        doc_filters = " or ".join([f"document_id eq '{doc}'" for doc in doc_ids])
        search_filter += f" and ({doc_filters})"

    results = _get_search_client().search(
        search_text=cleaned_query,
        filter=search_filter,
        vector_queries=[vector_query],
        query_type="semantic",
        semantic_configuration_name="default",
        top=top_k,
        select=["id", "content", "source", "document_id", "chunk_index"],
    )

    output: list[dict[str, Any]] = []
    for item in results:
        output.append(
            {
                "id": item.get("id"),
                "content": item.get("content"),
                "source": item.get("source"),
                "document_id": item.get("document_id"),
                "chunk_index": item.get("chunk_index"),
                "score": item.get("@search.score"),
                "reranker_score": item.get("@search.reranker_score"),
            }
        )
    return output