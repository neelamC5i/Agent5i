from hub.core.toolkit.tools.PdfWithImagesReaderTool import PdfWithImagesReaderTool
import time
import ast
import pickle as pkl
from hub.core.toolkit.tools.HLSCIBlobURLTool import (get_connection,
                                                     close_pool,
                                                     release_connection,
                                                     create_new_table_to_store,
                                                     insert_into_table,
                                                     get_tables_names,
                                                     fetch_blob_info,
                                                     num_data,
                                                     is_blob_id_present,
                                                     initialize_pool,
                                                     log_pool_state)
from langchain_community.callbacks.manager import get_openai_callback



class HLSCIBlobURLAgent:
    """
    metadata : dict
    - table_name : str, desc : The table in which we want to save the extracted data. If set to None, will pick `extracted_information` as table_name.
    - verbose : bool, desc : Setting as `True` prints intermediate statements
    - date : str, desc : Date for which we want to pick urls from db, if set to None, will automatically pick the today's date.
    - num_information : int, desc : Number of informations to pick from all informations, If set to None, will pick all the information. Default is None.
    """
    def __init__(self, metadata = {}):
        super().__init__()
        self.metadata = metadata
    
    
    def get_relevant_info(self, date):
        conn = get_connection()
        try:
            relevant_info = fetch_blob_info(conn, date)
        finally:
            release_connection(conn)
        return relevant_info


    def generate_information(self, relevant_info_, table_name = "extracted_information", verbose = False, num_information = None):
        if num_information is None:
            num_information = len(relevant_info_) - 1
        
        if verbose:
            print(f"relevant_info : \n{relevant_info}\n\n")
        
        relevant_info = relevant_info_[: num_information + 1]

        for i, x in enumerate(relevant_info):
            article_id = x["article_id"]
            if verbose:
                print(f"Starting processing for idx: {i + 1}")
            blob_data_x = ast.literal_eval(x["blobs"])
            
            if verbose:
                print(f"blob_data_x : {blob_data_x}")
                print(f"type(blob_data_x) : {type(blob_data_x)}")

            if blob_data_x is None:
                print("blob_data_x is None")
                continue

            for j, blob_itr in enumerate(blob_data_x):
                if verbose:
                    print(f"blob_itr : \n\n{blob_itr}\n\n")
                if verbose:
                    print(f"Starting processing for idx: {i + 1}, blob_idx : {j + 1}")

                url = blob_itr["blob_url"]
                blob_id = blob_itr["blob_id"]
                blob_url = url
                blob_uuid = blob_itr["blob_uuid"]
                
                if verbose:
                    print(f"type(blob_url) : {type(blob_url)}")
                    print(f"blob_url : {blob_url}")

                conn = get_connection()
                try:
                    is_blob_id_present_output =  is_blob_id_present(conn, table_name, blob_uuid)
                finally:
                    release_connection(conn)
                if is_blob_id_present_output:
                    if verbose:
                        print(f"blob_uuid : {blob_uuid} already present.")
                    continue

                if verbose:
                    print(f"Checked if blob_id {blob_id} present")
                    log_pool_state()

                
                if verbose:
                    print(f"Starting to generate information for blob_uuid : {blob_uuid}")

                fail_flag = False

                try:
                    output = PdfWithImagesReaderTool(metadata = {"pdf_url" : url, "verbose" : verbose})
                    output_message = ast.literal_eval(output["message"])
                    outputs = "\n".join(output_message["outputs"])
                    summaries = "\n".join(output_message["summaries"])
                except Exception as e:
                    fail_flag = True
                    output_message = "No Message"
                    outputs = "No Outputs"
                    summaries = "No Summaries"
                    print(f"Facing exception : {e}")

                
                

                if verbose:
                    print(f"Generated and Extracted information for {blob_uuid}")

                data_to_insert = {
                    "article_id" : article_id,
                    "blob_id" : blob_id,
                    "blob_url" : blob_url,
                    "blob_uuid" : blob_uuid,
                    "pdf_information" : outputs,
                    "pdf_summary" : summaries
                }

                if verbose:
                    print(f"Will start inserting blob_uuid : {blob_uuid} into table : {table_name}")

                
                conn = get_connection()
                try:
                    table_names = get_tables_names(conn)
                    if table_name not in table_names:
                        create_new_table_to_store(conn, table_name, verbose = verbose)
                        if verbose:
                            print(f"Created table : {table_name}")
                    if not fail_flag:
                        insert_into_table(conn, table_name, data_to_insert, verbose)
                        if verbose:
                            print(f"Inserted for blob_uuid : {blob_uuid} in table : {table_name}")
                finally:
                    release_connection(conn)

                if verbose:
                    print(f"Filled info in table : {table_name}")
                    log_pool_state()
                
                if verbose:
                    print(f"Completed processing for idx: {i + 1}, blob_idx : {j + 1}")
                time.sleep(2)
            if verbose:
                print(f"Completed processing for idx: {i + 1}")
        
        return

    def execute(self, input: str = "", metadata = {}):
        initialize_pool()
        table_name = metadata.get("table_name", "extracted_information")
        verbose = metadata.get("verbose", False)
        relevant_info = ast.literal_eval(metadata["relevant_info"])
        num_information = metadata.get("num_information", None)
        fin_relevant_info = []
        for x in relevant_info:
            blob_x = ast.literal_eval(x["blobs"])
            if blob_x is not None:
                fin_relevant_info.append(x)
        relevant_info = fin_relevant_info
        # relevant_info = self.get_relevant_info(date)

        conn = get_connection()
        try:
            all_tables = get_tables_names(conn)
            if verbose:
                if table_name not in all_tables:
                    print(f"New table detected : {table_name}")
                else:
                    print(f"Table already present : {table_name}")
            start_entry_count = 0
            if table_name in all_tables:
                start_entry_count = num_data(conn, table_name, verbose)
            if verbose:
                print(f"Initial Num of data in table : {table_name} is {start_entry_count}")
        finally:
            release_connection(conn)


        if verbose:
            print("Got table names and num of data in table")
            log_pool_state()

        


        if verbose:
            print(f"Total Number of relevant information found : {len(relevant_info)}")
            if num_information is not None:
                print(f"Number of relevant information picked : {min(len(relevant_info), num_information)}")
            else:
                print(f"Number of relevant information picked : {len(relevant_info)}")

        with get_openai_callback() as cb:
            self.generate_information(relevant_info_ = relevant_info,
                                      table_name = table_name,
                                      verbose = verbose,
                                      num_information = num_information)
        
        if verbose:
            print("#" * 100)
            print("Completed Extraction.")
            print("#" * 100)
        
        prompt_tokens = cb.prompt_tokens
        completion_tokens = cb.completion_tokens
        total_tokens = cb.total_tokens
        total_cost = cb.total_cost

        if verbose:
            print(f"Completed table filling : {table_name}")
            log_pool_state()

        conn = get_connection()
        try:
            all_tables = get_tables_names(conn)
            final_entry_count = 0
            if table_name in all_tables:
                final_entry_count = num_data(conn, table_name, verbose)
            if verbose:
                print(f"Final Num of data in table : {table_name} is {final_entry_count}")
        finally:
            release_connection(conn)

        if verbose:
            print(f"Before final return")
            log_pool_state()


        close_pool()
        return {
            "success": True,
            "message": f"Updated {table_name} with blob url information. Initial count : {start_entry_count}, Final count : {final_entry_count}",
            "metainfo": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "total_cost": total_cost,
            },
        }