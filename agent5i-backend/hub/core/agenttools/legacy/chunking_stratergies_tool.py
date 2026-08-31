import logging
from pathlib import Path
import time
import shutil
from hub.core.llm.prompts import get_gpt4v_chunking_system_prompt, get_gpt4v_chunking_user_prompt


# from hub.utils.custom_logging import setup_logging
from hub.utils.utils import convert_pdf2images
# from utils.dbhelper import DBHelper
from hub.core.llm.gpt4v_descriptor import GPT4VDescriptor
# from config import CHUNKING_CONFIG

from langchain_core.tools import tool, StructuredTool, BaseTool
from langchain_text_splitters import SemanticChunker
from langchain_openai import AzureOpenAIEmbeddings
from langchain_community.vectorstores import FAISS
import fitz 
import os
import json
from abc import ABC,abstractmethod
from langchain_community.callbacks import get_openai_callback



class ChunkingStrategy(ABC):
    @abstractmethod
    def chunk_document(self,pdf_file:Path,metadata:dict):
        pass


class GPT4VChunker(ChunkingStrategy):
    # def __init__(self) -> None:
    #     # config = chunking_config[client_name]
    #     # self.db_name = config["db_name"]
    #     # self.collection_name = config["collection_name"]
    #     self.sleep_time = config["sleep_time"]

    # def chunk_document(self, pdf_file: Path, image_dir: Path):
     def chunk_document(self, pdf_file: Path, metadata:dict):
        system_prompt = get_gpt4v_chunking_system_prompt()
       
        base_output_dir=Path("output")
       
        pdf_name=pdf_file.stem
        image_dir=base_output_dir/pdf_name/"images"
        output_dir=base_output_dir/pdf_name/"chunks"

        output_dir.mkdir(parents=True, exist_ok=True)
    
        #convert pdf to img
        pdf_images = convert_pdf2images(pdf_path=pdf_file, image_dir=image_dir)
        page_chunks = []
        # documents = []
        chunks = []

        with get_openai_callback() as cb:
            for page_image in pdf_images:
                page_num = page_image.stem.split('_')[1]
                ai_prompt = get_gpt4v_chunking_user_prompt(
                    previous_page_chunks=page_chunks)
                
                #process img and generate chunk description
                gpt4v_descriptor = GPT4VDescriptor(system_prompt=system_prompt)
                page_chunks = gpt4v_descriptor.get_description(
                    image_path=page_image, ai_prompt=ai_prompt)
                
                chunk = {
                    "file_name": pdf_file.name,
                    "page_num": page_num,
                    "chunks": page_chunks
                }
                # self.__insert_page_chunk(chunk=chunk)
                chunks.append(chunk)

            prompt_tokens = cb.prompt_tokens
            completion_tokens = cb.completion_tokens
            total_tokens = cb.total_tokens
            total_cost = cb.total_cost
            

        self.save_chunks_tojson(pdf_file.name,chunks,output_dir)
            # time.sleep(self.sleep_time)


        meta_info={
             
                "prompt_tokens": prompt_tokens,  
                "completion_tokens": completion_tokens, 
                "total_tokens": total_tokens,  
                "total_cost": total_cost,  
        }

        return {
        "success": True,
        "message": chunks,
        "metainfo": meta_info   
         }
     

     def save_chunks_tojson(self,file_name,chunks,output_dir):

        json_file_path=output_dir/f"{file_name}_chunks.json"
     
       
        with open(json_file_path, 'w') as json_file:
                    json.dump(chunks, json_file, indent=4)
               

    # def __insert_page_chunk(self, chunk):
    #     db_helper = DBHelper()
    #     db_helper.get_connection(self.db_name)
    #     collection_name = self.collection_name
    #     db_helper.insert_doc(collection=collection_name, doc=chunk)
    #     db_helper.close_connection()

    # def get_page_chunks(self, file_name, page_num):
    #     db_helper = DBHelper()
    #     db_helper.get_connection(self.db_name)
    #     collection_name = self.collection_name
    #     query = {
    #         "file_name": file_name,
    #         "page_num": str(page_num)
    #     }
    #     existing_docs = db_helper.find_all_study_records(
    #         collection=collection_name, query=query)
    #     db_helper.close_connection()
    #     if existing_docs:
    #         logger.info("document already exists in DB")
    #         return existing_docs[0]["chunks"]

    # def get_document_chunks(self, file_name):
    #     db_helper = DBHelper()
    #     db_helper.get_connection(self.db_name)
    #     collection_name = self.collection_name
    #     query = {
    #         "file_name": file_name,
    #     }
    #     existing_docs = db_helper.find_all_study_records(
    #         collection=collection_name, query=query)
    #     db_helper.close_connection()
    #     if existing_docs:
    #         return existing_docs
    #     else:
    #         logger.info(f"Chunks not found in DB for {file_name}")
    #         return None



# Tool to extract and search through a PDF using Azure OpenAI embeddings
class SemanticChunking(ChunkingStrategy):
    def chunk_document(self,pdf_file:Path, metadata:dict):
        """
        Tool to read, chunk, and search through a PDF document.
        
        Args:
            metadata (dict): Contains the file path of the PDF and the query.
        
        Returns:
            dict: The search result along with the context extracted from the PDF.
        """
        
        os.environ["OPENAI_API_KEY"] = os.getenv('AZURE_OPENAI_API_KEY')
        content = self.read_pdf_to_string(pdf_file)
        # path = metadata.get("pdf_path", "")
        # query = metadata.get("query", "")
        base_output_dir=Path("output")
       
        pdf_name=pdf_file.stem
        output_dir=base_output_dir/pdf_name/"chunks"
        output_dir.mkdir(parents=True, exist_ok=True)
            
        text_splitter = SemanticChunker(AzureOpenAIEmbeddings(), breakpoint_threshold_type='percentile', breakpoint_threshold_amount=75)
        
        # Split the content into chunks
        docs = text_splitter.create_documents([content])
        
        embeddings = AzureOpenAIEmbeddings()
        vectorstore = FAISS.from_documents(docs, embeddings)
        # chunks_query_retriever = vectorstore.as_retriever(search_kwargs={"k": 2})

        # context = retrieve_context_per_question(query, chunks_query_retriever)
        # show_context(context)
        self.save_chunks_tojson(pdf_file.name, docs)

        meta_info={
             
                "prompt_tokens": 0,  
                "completion_tokens": 0, 
                "total_tokens": 0,  
                "total_cost": 0,  
        }

        return {
        "success": True,
        "message": docs,
        "metainfo": meta_info   
         }

# Function to read the PDF and convert it to text
    def read_pdf_to_string(path):
        """
        Reads a PDF file and returns its content as a string.
        return: str, text content of the PDF
        """
        document = fitz.open(path)

        full_text = ""
        for page_num in range(document.page_count):
            page = document.load_page(page_num) 
            full_text += page.get_text()  
        
        document.close()
        
        return full_text
    
    def save_chunks_tojson(self,file_name,chunks,output_dir):

        json_file_path=output_dir/f"{file_name}_chunks.json"
     
        # try:
        with open(json_file_path, 'w') as json_file:
                    json.dump(chunks, json_file, indent=4)

    
    
CHUNKING_STRATEGIES={
    "vision": GPT4VChunker,
    "semantic": SemanticChunking,
}

# Main function to handle chunking selection based on user input
def chunk_document(metadata={}):

    # Get the chunking strategy from metadata
    chunking_strategy = metadata.get("chunking_strategy")
    pdf_file = Path(metadata.get("file_path"))

    # Check if the strategy exists
    if chunking_strategy not in CHUNKING_STRATEGIES:
        return {"success": False, "message": f"Invalid chunking strategy: {chunking_strategy}"}

    # Retrieve the corresponding chunking strategy class
    strategy_class = CHUNKING_STRATEGIES[chunking_strategy]

    # Instantiate the strategy class
    strategy = strategy_class()
    #  run the chunking process
    chunks = strategy.chunk_document(pdf_file, metadata)

    return {
        "success": True,
        "message": f"Document chunked using {chunking_strategy} strategy",
        "chunks": chunks
    }

