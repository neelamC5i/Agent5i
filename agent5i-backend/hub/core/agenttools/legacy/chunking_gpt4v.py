import logging
from pathlib import Path
import time
import shutil

from utils.custom_logging import setup_logging
from utils.utils import convert_pdf2images
# from utils.dbhelper import DBHelper
from core.llm.prompts import get_gpt4v_chunking_system_prompt, get_gpt4v_chunking_user_prompt
from core.llm.gpt4v_descriptor import GPT4VDescriptor
# from config import CHUNKING_CONFIG

from langchain_core.tools import tool, StructuredTool, BaseTool

setup_logging()
logger = logging.getLogger("project_logger")


class GPT4VChunker:
    # def __init__(self) -> None:
    #     # config = chunking_config[client_name]
    #     # self.db_name = config["db_name"]
    #     # self.collection_name = config["collection_name"]
    #     self.sleep_time = config["sleep_time"]

    def chunk_document(self, pdf_file: Path, image_dir: Path):
        system_prompt = get_gpt4v_chunking_system_prompt()
        #convert pdf to img
        pdf_images = convert_pdf2images(pdf_path=pdf_file, image_dir=image_dir)
        page_chunks = []
        # documents = []
        chunks = []
        for page_image in pdf_images:
            page_num = page_image.stem.split('_')[1]
            logger.info(f"Processing {page_image} page_num: {page_num}/{len(pdf_images)}")

            # existing_chunks = self.get_page_chunks(
            #     file_name=pdf_file.name, page_num=page_num)
            # if existing_chunks:
            #     logger.info("Chunk already exists in DB, so skipping GPT4V")
            #     page_chunks = existing_chunks
            #     chunks.append(page_chunks)
            #     continue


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
            # time.sleep(self.sleep_time)
        return chunks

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

@tool
def chunk_document(metadata:dict)->dict:
    """
    Tool to chunk a PDF document into smaller sections using GPT-4V

    Args:
        metadate (dict): Input data containing path to PDF file

    Returns:
        dict: return chunks in json 
    """

    file_path=metadata.get("file_path")

    if not file_path:
        return{
            "success":False,
            "message":"Error: Missing 'file_path' in metadata",
            "metainfo":{}

        }
    input_file = Path(file_path)
    #save img after converting pdf
    image_dir = input_file.parent/ input_file.stem
    # image_dir.mkdir(parents=True, exist_ok=True)

    chunker = GPT4VChunker()
    chunks = chunker.chunk_document(pdf_file=input_file, image_dir=image_dir)
    
    # shutil.move(pdf_file, processed_dir)

    # meta_info = {
    #     "prompt_tokens": 0,
    #     "completion_tokens": 0,
    #     "total_tokens": 0,
    #     "total_cost": 0,
    # }

    return {
        "success":True,
        "message": f"Document chunked successfully:",
        "metainfo": {
            "total_pages": len(chunks),
            "image_dir": str(image_dir),
            "chunks": chunks
        }
    }

# def __test():
#     client_name = "hr"
#     # input_dir = Path(
#     #     '/home/sujithkumar/git/Supersearch/api/src/data/hr/Policies 211024')
#     input_dir=Path('/home/shreshtamallikarjun/DAWN.pdf')
    
#     processed_dir = input_dir / "processed_files"
#     processed_dir.mkdir(parents=True, exist_ok=True)
#     pdf_files = list(input_dir.glob('*.pdf'))
#     total_files = len(pdf_files)
#     for i, pdf_file in enumerate(pdf_files):
#         print(f"Processing Doc({i}/{total_files}): {pdf_file}")
#         image_dir = input_dir / pdf_file.stem
#         chunker = GPT4VChunker(
#             chunking_config=CHUNKING_CONFIG, client_name=client_name)
#         chunker.chunk_document(pdf_file=pdf_file, image_dir=image_dir)
#         shutil.move(pdf_file, processed_dir)

# if __name__ == "__main__":
#     __test()
