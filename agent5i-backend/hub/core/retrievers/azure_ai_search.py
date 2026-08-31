import json
import re
from typing import List
from azure.search.documents import SearchClient
import os
from langchain.callbacks import get_openai_callback
from hub.config import AZURE_CHUNK_CONFIG


import logging

import pandas as pd
# from config import AZ_NLQ_CREDS, MI_credential, token_provider, DB_CREDS
from azure.search.documents.models import VectorizedQuery
from langchain_openai import AzureOpenAIEmbeddings
from azure.core.credentials import AzureKeyCredential
# from azure.search.documents.models import QueryType, QueryCaptionType, QueryAnswerType
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    ExhaustiveKnnAlgorithmConfiguration,
    ExhaustiveKnnParameters,
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    SearchIndex,
    SearchField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    HnswParameters,
    SemanticSearch,
    VectorSearch,
    VectorSearchAlgorithmKind,
    VectorSearchProfile,
    SearchIndex,
    SemanticConfiguration,
    SemanticPrioritizedFields,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    ExhaustiveKnnParameters,
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    SearchIndex,
    SearchField,
    SemanticConfiguration,
    SemanticField,
    VectorSearch,
    HnswParameters,
    VectorSearch,
    VectorSearchAlgorithmKind,
    VectorSearchAlgorithmMetric,
    VectorSearchProfile,
)


class AzureAISearch:
    """Class to connect to Azure search AI 
    along with uploading documents and generating embeddings."""

    def __init__(self, config):
        self.config = config
        # self.create_and_update_index()
        self.search_client, self.llm = self.get_vectordb()


    def get_documents(self,chunks_file):
        """ Load documents from a JSON file and prepare them for indexing."""
        # try:
            # logger.info(f"Getting few shots from DB...")
            # sql_db = DBHelper()
            # sql_db.get_connection(db_name=self.config["db_name"])
            # page_chunks = sql_db.find_all_study_records(
                # collection=self.config["db_table_name"])
        documents = []
        if not chunks_file:
            raise ValueError("No chunks file provided.")
        try:
                with open(chunks_file, 'r') as file:
                    page_chunks = json.load(file)

                if page_chunks:
                    # page_chunks = page_chunks[:3]
                    # logger.info(f"Converting each chunk as a document...")
                    for id, page in enumerate(page_chunks):
                        if page["chunks"]:
                            page_details = {
                                # "id": str(id),
                                # "db_id": str(page["_id"]),
                                "file_name": page["file_name"],
                                "page_num": page["page_num"],
                                # "embedding": self.generate_embeddings()
                            }

                            for chunk_id, chunk in enumerate(page["chunks"]):
                                # page_details["id"] = str(chunk_id)
                                chunk_details = dict()
                                chunk_details["embedding_content"] = json.dumps(
                                    chunk)
                                
                                with get_openai_callback() as cb:
                                    embedding = self.generate_embeddings([chunk_details["embedding_content"]])[0]
                                # chunk_details["embedding"] = self.generate_embeddings( documents=[chunk_details["embedding_content"]])[0]
                                chunk_details["embedding"] = embedding

                                documents.append(
                                    {**page_details, **chunk_details}
                                    # page_details
                                )

                    documents = pd.DataFrame(documents)
                    # documents["embedding"] = self.generate_embeddings(
                    #     documents=documents["embedding_content"].to_list())
                   
                   #name page no ,chunk_id
                    documents["id"] = documents.index.astype(
                        str).to_list()  
                    return documents.to_dict(orient="records")
        

        except Exception as e:
                    print(e)
                    return []

    def generate_embeddings(self, documents: list):
        # logger.info(f"Generating embeddings for the documents...")
        # print(json.dumps(self.config, indent=4))
        model = AzureOpenAIEmbeddings(
            azure_endpoint=self.config["embed_service_endpoint"], model=self.config['embed_model'], api_key=self.config["embed_service_key"], max_retries=4, retry_max_seconds=10000)
        # print(model)

        with get_openai_callback() as cb:
            embeddings = model.embed_documents(documents)

        prompt_tokens = cb.prompt_tokens
        completion_tokens = cb.completion_tokens
        total_tokens = cb.total_tokens
        total_cost = cb.total_cost

        return embeddings
        # return model.embed_documents(documents)

    def create_and_update_index(self,chunks_file):
        """Create index from json file"""
        documents = self.get_documents(chunks_file)
        credential = AzureKeyCredential(self.config['service_key'])
        index_client = SearchIndexClient(
            endpoint=self.config['service_endpoint'], credential=credential)
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String,
                        key=True, sortable=True,
                        filterable=True, facetable=True),
            # SearchableField(name="db_id", type=SearchFieldDataType.String),
            SearchableField(name="file_name", type=SearchFieldDataType.String,filterable=True),
            SearchableField(name="page_num",
                            type=SearchFieldDataType.String),
            SearchableField(name="embedding_content",
                            type=SearchFieldDataType.String),
            # SearchableField(name="filename", type=SearchFieldDataType.String,
            #                 filterable=True, facetable=True),
            SearchField(name="embedding", type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                        searchable=True, vector_search_dimensions=self.config['embed_length'],
                        vector_search_profile_name="myHnswProfile")
        ]

        # Configure the vector search configuration
        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(
                    name="myHnsw",
                    kind=VectorSearchAlgorithmKind.HNSW,
                    parameters=HnswParameters(
                        m=4,
                        ef_construction=400,
                        ef_search=500,
                        metric=VectorSearchAlgorithmMetric.COSINE
                    )
                ),
                ExhaustiveKnnAlgorithmConfiguration(
                    name="myExhaustiveKnn",
                    kind=VectorSearchAlgorithmKind.EXHAUSTIVE_KNN,
                    parameters=ExhaustiveKnnParameters(
                        metric=VectorSearchAlgorithmMetric.COSINE
                    )
                )
            ],
            profiles=[
                VectorSearchProfile(
                    name="myHnswProfile",
                    algorithm_configuration_name="myHnsw",
                ),
                VectorSearchProfile(
                    name="myExhaustiveKnnProfile",
                    algorithm_configuration_name="myExhaustiveKnn",
                )
            ]
        )

        # semantic_config = SemanticConfiguration(
        #     name="my-semantic-config",
        #     prioritized_fields=SemanticPrioritizedFields(
        #         content_fields=[SemanticField(field_name="line")],
        #         keywords_fields=[SemanticField(field_name="filename")]
        #     )
        # )

        # Create the semantic settings with the configuration
        # semantic_search = SemanticSearch(configurations=[semantic_config])

        # Create the search index with the semantic settings
        index = SearchIndex(name=self.config['index_name'], fields=fields,
                            vector_search=vector_search,
                            # semantic_search=semantic_search
                            )
        # logger.info(
            # f"Deleting existing index for recreation, indexsearch_client_name: {self.config['index_name']}")
        # index_client.delete_index(index)

        result = index_client.create_or_update_index(index)
        # logger.info(f' {result.name} created')
        print(f' {result.name} created')

        search_client = SearchClient(
            endpoint=self.config['service_endpoint'], index_name=self.config['index_name'], credential=credential)

        result = search_client.upload_documents(documents)

        # logger.info(f"Uploaded {len(documents)} documents")
          
    def update_index(self,chunks_file):
        """updates an existing index

        Args:
            chunks_file:chunks stored in json file
        """

        doc_count=self.get_document_count()
        print(doc_count)
        docs=self.get_documents(chunks_file)

        for doc in docs:
            doc["id"] = str(int(doc["id"]) + doc_count)
            print(doc["id"])
        print(docs[0])

        result = self.search_client.upload_documents(docs)
        doc_count_after=self.get_document_count()
        print(doc_count_after)

         

    def get_vectordb(self):
        """Get vector db connection"""
        # vector_store_address = self.config["service_endpoint"]
        credential = AzureKeyCredential(self.config["service_key"])
        search_client = SearchClient(
            endpoint=self.config["service_endpoint"], index_name=self.config["index_name"], credential=credential)
        llm = AzureOpenAIEmbeddings(azure_endpoint=self.config["embed_service_endpoint"],
                                    model=self.config["embed_model"], api_key=self.config["embed_service_key"], max_retries=4, retry_max_seconds=10000)

        # fields = [
        #     SimpleField(name="id", type=SearchFieldDataType.String,
        #                 key=True, sortable=True,
        #                 filterable=True, facetable=True),
        #     SearchableField(name="line", type=SearchFieldDataType.String),
        #     SearchField(
        #         name="embedding",
        #         type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
        #         searchable=True,
        #         vector_search_dimensions=self.config["length"],
        #         vector_search_configuration="myHnswProfile",
        #     )
        # ]

        # semantic_configuration_name = "my-semantic-config"
        # semantic_config = SemanticConfiguration(
        #     name=semantic_configuration_name,
        #     prioritized_fields=SemanticPrioritizedFields(
        #         content_fields=[SemanticField(field_name="line")],
        #         keywords_fields=[SemanticField(field_name="filename")]
        #     )
        # )

        # vector_store = AzureSearch(
        #     azure_search_endpoint=vector_store_address,
        #     azure_search_key=vector_store_password,
        #     semantic_configurations=[semantic_config],
        #     semantic_configuration_name=semantic_configuration_name,
        #     index_name=self.config["index_name"],
        #     fields=fields,
        #     embedding_function=open_embeddings.embed_query,
        #     query_type=QueryType.SEMANTIC,
        #     query_caption=QueryCaptionType.EXTRACTIVE,
        #     query_answer=QueryAnswerType.EXTRACTIVE,
        # )

        # logger.info("Sucessfully Establish a Azure search connection!")

        return search_client, llm


    def get_document_count(self):
        doc_count = self.search_client.get_document_count()
        # logger.info(f"No of document in index is: {doc_count}")
        return doc_count



def AzureAISearchTool(metadata={})->dict:
    """ Use this tool to perform a search query using Azure AI Search.

    Args:
        metadata : chunks_file: The path to the JSON file containing chunk data.

    Returns:
        Number of documents indexed.
    """

    try:
        # config=metadata.get("config",{})
        chunks_file = metadata.get("chunks_file", [])
    # query=metadata.get("query",{})
    # top_k=metadata.get("top_k",{})
        if not chunks_file:
            raise ValueError("Missing chunks or config data.")

        print("===============================================================1")
        index_instance=AzureAISearch(config=AZURE_CHUNK_CONFIG)
        print("===============================================================2")

        # index_instance.update_index(chunks_file)
        index_instance.create_and_update_index(chunks_file)      
        print("===============================================================3")  

        # meta_info = {
        #     # "total_documents": index_instance.get_document_count(),
        #     # "total_chunks": sum([len(doc.get("embedding_content", "").split()) for doc in documents]),
        #     # "indexing_time": "Placeholder for actual time",
        #     # "total_cost": 0, 
        #     #  meta_info={
        # meta_info={
        #         "prompt_tokens": prompt_tokens,  
        #         "completion_tokens": completion_tokens, 
        #         "total_tokens": total_tokens,  
        #         "total_cost": total_cost,  
        # } 
        
        # index_instance.update_index()
        return {
            "success": True,
            "message": f"Indexed {index_instance.get_document_count()} documents successfully.",
            # "metainfo": meta_info,
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Error indexing the chunked data: {str(e)}",
            "metainfo": {},
        }
