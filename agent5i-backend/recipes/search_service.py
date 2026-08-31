import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchFieldDataType,
    SearchField, VectorSearch, HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
from azure.search.documents import SearchClient
from openai import AzureOpenAI

_SEARCH_ENDPOINT = os.environ["AZURE_SEARCH_ENDPOINT"]
_SEARCH_KEY      = os.environ["AZURE_SEARCH_KEY"]
_EMBED_ENDPOINT  = os.environ["AZURE_EMBEDDING_ENDPOINT"]
_EMBED_KEY       = os.environ["AZURE_EMBEDDING_API_KEY"]
_EMBED_DEPLOY    = os.environ["AZURE_EMBEDDING_DEPLOYEMENT"]


def _index_name_for_user(user_id: int) -> str:
    return f"execution-history-user-{user_id}"

def ensure_user_index(user_id: int):
    """Create the per-user execution history index if it does not already exist."""
    index_name = _index_name_for_user(user_id)
    client = SearchIndexClient(
        endpoint=_SEARCH_ENDPOINT,
        credential=AzureKeyCredential(_SEARCH_KEY),
    )
    existing = list(client.list_index_names())

    if index_name in existing:
        return

    index = SearchIndex(
        name=index_name,
        fields=[
            SimpleField(name="id",           type=SearchFieldDataType.String, key=True),
            SimpleField(name="execution_id",  type=SearchFieldDataType.Int64,  filterable=True),
            SimpleField(name="recipe_id",     type=SearchFieldDataType.Int64,  filterable=True),
            SimpleField(name="status",        type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="executed_at",   type=SearchFieldDataType.String, filterable=True, sortable=True),
            SearchableField(name="recipe_name",   type=SearchFieldDataType.String),
            SearchableField(name="summary_text",  type=SearchFieldDataType.String),
            SearchField(
                name="text_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=1536,
                vector_search_profile_name="hnsw-profile",
            ),
        ],
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")],
            profiles=[VectorSearchProfile(name="hnsw-profile", algorithm_configuration_name="hnsw-config")],
        ),
    )
    client.create_index(index)

def _build_summary_text(execution) -> str:
    """Build a searchable text summary from an ExecutionHistory record."""
    recipe_name = ""
    node_names = []
    try:
        recipe_name = execution.recipe.name
    except Exception:
        pass

    recipe_data = execution.recipe_data or {}
    for node in recipe_data.get("nodes", []):
        name = (node.get("data") or {}).get("name", "")
        if name:
            node_names.append(name)

    parts = [f"Recipe: {recipe_name}"] if recipe_name else []
    parts.append(f"Status: {execution.status}")
    if node_names:
        parts.append(f"Steps: {', '.join(node_names)}")
    if execution.error:
        parts.append(f"Error: {execution.error[:300]}")
    if execution.executed_at:
        parts.append(f"Executed: {execution.executed_at.strftime('%Y-%m-%d %H:%M')}")

    return "\n".join(parts)

def _embed(text: str) -> list[float]:
    openai_client = AzureOpenAI(
        azure_endpoint=_EMBED_ENDPOINT,
        api_key=_EMBED_KEY,
        api_version="2023-05-15",
    )
    response = openai_client.embeddings.create(
        input=text,
        model=_EMBED_DEPLOY,
    )
    return response.data[0].embedding

def index_execution(execution_id: int, db_used: str = "default"):
    """Embed and upsert a single ExecutionHistory record into the user's Azure AI Search index."""
    from recipes.models import ExecutionHistory
    try:
        execution = ExecutionHistory.objects.using(db_used).select_related("recipe__author").get(id=execution_id)
    except ExecutionHistory.DoesNotExist:
        return

    user_id = execution.recipe.author_id if execution.recipe else None
    if user_id is None:
        return

    ensure_user_index(user_id)

    summary = _build_summary_text(execution)
    vector = _embed(summary)

    doc = {
        "id":           str(execution.id),
        "execution_id": execution.id,
        "recipe_id":    execution.recipe_id,
        "status":       execution.status,
        "executed_at":  execution.executed_at.isoformat() if execution.executed_at else "",
        "recipe_name":  execution.recipe.name if execution.recipe else "",
        "summary_text": summary,
        "text_vector":  vector,
    }

    search_client = SearchClient(
        endpoint=_SEARCH_ENDPOINT,
        index_name=_index_name_for_user(user_id),
        credential=AzureKeyCredential(_SEARCH_KEY),
    )
    search_client.upload_documents([doc])

    ExecutionHistory.objects.using(db_used).filter(id=execution_id).update(is_search_indexed=True)

def search_executions(query: str, user_id: int, limit: int = 10, status: str | None = None) -> list[dict]:
    """
    Embed the query and perform a hybrid vector + keyword search over the user's execution history.
    Each user has their own index so no user_id filter is required.
    """
    vector = _embed(query)
    from azure.search.documents.models import VectorizedQuery

    index_name = _index_name_for_user(user_id)

    # If the user has never run a workflow their index won't exist yet — return empty.
    index_client = SearchIndexClient(
        endpoint=_SEARCH_ENDPOINT,
        credential=AzureKeyCredential(_SEARCH_KEY),
    )
    if index_name not in list(index_client.list_index_names()):
        return []

    search_client = SearchClient(
        endpoint=_SEARCH_ENDPOINT,
        index_name=index_name,
        credential=AzureKeyCredential(_SEARCH_KEY),
    )

    filter_expr = f"status eq '{status}'" if status else None

    results = search_client.search(
        search_text=query,
        vector_queries=[
            VectorizedQuery(
                vector=vector,
                k_nearest_neighbors=limit,
                fields="text_vector",
            )
        ],
        filter=filter_expr,
        select=["execution_id", "recipe_id", "recipe_name", "status", "executed_at"],
        top=limit,
    )

    return [
        {
            "execution_id": r["execution_id"],
            "recipe_id":    r["recipe_id"],
            "recipe_name":  r["recipe_name"],
            "status":       r["status"],
            "executed_at":  r["executed_at"],
            "score":        r["@search.score"],
        }
        for r in results
    ]