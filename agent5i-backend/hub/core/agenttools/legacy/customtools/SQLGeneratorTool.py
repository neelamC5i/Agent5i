"""
Sql generator tool to generate SQL queries based on user input.
"""

import os
from langchain_core.tools import BaseTool
from hub.core.llm.base import get_llm_instance

from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential
from langchain_openai import AzureOpenAIEmbeddings

import logging
logging.basicConfig(level=logging.INFO)

from dotenv import load_dotenv

load_dotenv()

class AzureSearch_nlq_sql_db:
    """Class to connect to Azure search AI"""
 
    def __init__(self):
        self.key = os.getenv("AZURE_AI_KEY")
        self.endpoint = os.getenv("AZURE_AI_ENDPOINT")
        self.index_name = "digibook3-index"
        self.embed_deployment = "text-embedding-ada-002"
        
        self.credential = AzureKeyCredential(self.key)
        self.search_client, self.llm = self.get_vectordb()
 
    def get_vectordb(self):
        """Get vector db connection"""
        search_client = SearchClient(
            endpoint=self.endpoint,
            index_name=self.index_name,
            credential=self.credential
        )
        
        llm = AzureOpenAIEmbeddings(
            azure_deployment=self.embed_deployment,
        )
        
        return search_client, llm
    
    def invoke_index(self, query):
        """Search the index for similar SQL examples"""
        # Generate embedding for the query
        embedding = self.llm.embed_query(text=query)
        
        # Create a vector query
        vector_query = VectorizedQuery(
            vector=embedding, 
            k_nearest_neighbors=5, 
            fields="embedding", 
            exhaustive=True
        )
 
        # Search using both text and vector
        results = self.search_client.search(  
            search_text=query,  
            vector_queries=[vector_query],
            select=["question", "sql", "explanation"],
            top=2
        )
 
        # Format the results
        formatted_examples = []
        for i, result in enumerate(results, 1):
            formatted_examples.append(
                f"Example {i}:\n"
                f"Question: {result['question']}\n"
                f"SQL: {result['sql']}\n"
                f"Explanation: {result.get('explanation', '')}\n"
            )
        
        if not formatted_examples:
            return "No similar SQL examples found."
            
        return "\n".join(formatted_examples)

azure_search = AzureSearch_nlq_sql_db()

def retrieve_sql_examples(query: str) -> str:
    """Retrieve similar SQL examples that match the user's question using Azure AI Search.
    This tool finds SQL patterns for complex analytical queries like year-over-year comparisons.
    """
    try:
        logging.info(f"retrieve_sql_examples called with query: {query}")
        results=azure_search.invoke_index(query)
        logging.info(f"Azure Search returned examples: {results}")
        return results

    except Exception as e:
        return f"Error retrieving SQL examples: {str(e)}"

class SQLGeneratorTool(BaseTool):
    """SQL Generator Tool to generate SQL queries based on user input."""

    name: str = "sql_generator_tool"
    description: str = (
        "SQL Generator Tool to generate SQL queries based on user input. "
        "This tool is useful for generating SQL queries for complex analytical tasks. "
        "Input: Reframed user query. "
        "domain_knowledge: Domain knowledge provided by the business analyst. "
        "Output: Generated SQL query."
    )
    
    def _run(
        self,
        query: str,
        domain_knowledge: str = None,
    ) -> str:
        """Use the tool."""

        few_shot_examples = retrieve_sql_examples(query)

        llm = get_llm_instance(
            model_name="gpt-4o-mini",
        )
        response = llm.invoke(
            "You are a SQL Generator Agent. Your task is to generate a single, correct SQL query "
            "based on the reframed technical question and the business analysis provided.\n"
            f"Here is the user query: {query}\n"
            f"Here is the business analysis: {domain_knowledge}\n"
            f"Here are some similar SQL examples:\n{few_shot_examples}\n"
            "Carefully study the examples to understand the structure, style, and conventions used.\n"
            "Then, generate ONE valid SQL query that best answers the current question, using only syntax compatible with SQLite.\n"
            "\n"
            "Important SQLite-specific guidelines:\n"
                "- Avoid unsupported functions like EXTRACT, ILIKE, or ARRAY\n"
                "- Use `strftime('%Y', 'now')` or similar for date parts; use `CAST(... AS INTEGER)` where needed\n"
                "- Use `LIKE` (not ILIKE) for case-insensitive string matching (assume all text is lowercase)\n"
                "- Use `0` and `1` for boolean values (e.g., `IsDeleted = 0`)\n"
                "- Use `LIMIT` to restrict output if applicable\n"
                "- Favor simple string functions (e.g., `LOWER`, `SUBSTR`, `INSTR`) over complex expressions\n"
                "\n"
            "Return ONLY the final SQL query, with no commentary or explanation.\n"
        )

        return response.content

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)