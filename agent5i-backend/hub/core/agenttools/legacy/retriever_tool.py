
import json
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from langchain_openai import AzureOpenAIEmbeddings
from azure.core.credentials import AzureKeyCredential
from langchain.callbacks import get_openai_callback 
from hub.core.retrievers.azure_ai_search import AzureAISearch
from azure.search.documents import SearchClient
from hub.config import AZURE_CHUNK_CONFIG


def retriever(metadata={}):
        """
        Invoke Azure AI Search index to retrieve documents based on the query.

        Args:
            index (str): The name of the index to use for the search.
            query (str): The search query to use for retrieving documents.
        Returns:
            dict: A dictionary containing the search results
        """
        # Set the search client to the specified index
        # self.search_client.index_name = index
         
        index_name = metadata.get("index_name", "")
        query = metadata.get("query", "")
        file_name=metadata.get("file_name","")

    
        top_k=8

        if not index_name or not query:
            raise ValueError("Missing index name or query data.")
        
        index_instance = AzureAISearch(config=AZURE_CHUNK_CONFIG)
    
        with get_openai_callback() as cb:
            embedding = index_instance.llm.embed_query(text=query)

            prompt_tokens = cb.prompt_tokens
            completion_tokens = cb.completion_tokens
            total_tokens = cb.total_tokens
            total_cost = cb.total_cost

            vector_query = VectorizedQuery(
            vector=embedding, k_nearest_neighbors=top_k, fields="embedding", exhaustive=True
        )
            
        filter_condition=None
        if file_name:
             filter_condition=f"file_name eq '{file_name}'"
             

        # Execute the search
        results = index_instance.search_client.search(
            vector_queries=[vector_query],
            select=["id", "file_name", "page_num", "embedding_content"],
            top=top_k,
            filter=filter_condition
        )

        # Parse the results
        top_results = []
        for result in results:
            resp = {
                "id": result["id"],
                "file_name": result["file_name"],
                "page_num": result["page_num"],
                "embedding_content": json.loads(result["embedding_content"]),
                "score": result["@search.score"],
            }
            top_results.append(resp)

        meta_info = {
            "prompt_tokens": prompt_tokens, 
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
        }

        metadata = {
            "query": query,
            # "top_k": top_k,
            "index_used": index_name,
            "total_results": len(top_results),
        }

        return {
            "success": True,
            "message": top_results,
            "metadata": metadata,
            "metainfo": meta_info,
        }
