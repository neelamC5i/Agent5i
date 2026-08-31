# This is a sample file to help create agents.

"""
Module Name: DocumentCheckerAgent.py
Description: This module contains the DocumentCheckerAgent class.
"""

import ast
import copy
import re
import asyncio
from typing import List, Dict, Any, Optional
from tqdm import tqdm
from retry import retry
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import Field, create_model
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.DocumentCheckerAgent import (
    SYSTEM_PROMPT
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class DocumentCheckerAgent:
    """
    Class for the DocumentCheckerAgent.
    A generic document checker that works with any dataset using column names specified in metadata.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o-mini")
        else:
            self.model_name = metadata.get("model", "gpt-4o-mini")
        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id","")

        # Parse delay range from metadata or use default (1-2 seconds)
        delay_min = float(metadata.get("delay_min", 1.0))
        delay_max = float(metadata.get("delay_max", 2.0))
        self.delay_range = (delay_min, delay_max)
        
        # Maximum retries for rate-limited requests
        self.max_retries = int(metadata.get("max_retries", 3))
        # Base delay for exponential backoff (in seconds)
        self.base_delay = float(metadata.get("base_delay", 2.0))
        
        # Get fields from metadata
        self.fields = self.parse_output(metadata, {})
        
        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)

        self.MEMORY_KEY = "chat_history"

        # Format system prompt
        self.CHECKER_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT)
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.CHECKER_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Content: {input}"),
                ("human", "Search String: {search_string}")
            ]
        )

        self.MetadataModel = self.create_pydantic_model()
        self.llm_with_structure = self.llm.with_structured_output(self.MetadataModel)
        self.model = self.prompt | self.llm_with_structure

    def create_pydantic_model(self) -> Any:
        """
        Dynamically create a Pydantic class based on user-provided fields.
        
        Returns:
        - A Pydantic model class.
        """
        field_definitions = {
            field_name: (field_info['type'], Field(description=field_info['description']))
            for field_name, field_info in self.fields.items()
        }
        
        return create_model('Metadata', **field_definitions)

    def parse_prompt(self, metadata: Dict[str, Any], prompt) -> str:
        """
        Parse the system prompt from metadata.
        
        Args:
        - metadata: The metadata to parse
        
        Returns:
        - The formatted system prompt
        """
        rules = self.parse_literal(metadata.get("rules", "[]"), [])
        
        for rule in rules:
            prompt += f"\n{rule['rulename']}: {rule['ruleDescription']}"
        
        return prompt

    def parse_output(self, metadata: Dict[str, Any], default: Any) -> Dict[str, Any]:
        """
        Parse the outputType metadata into a dictionary.
        
        Args:
        - metadata: The metadata to parse
        - default: The default value to return if parsing fails
        
        Returns:
        - The parsed outputType metadata or the default value
        """
        try:
            output_type = self.parse_literal(metadata.get("outputType", "[]"), [])
            output_fields = {}
            
            for field in output_type:
                output_fields[field["outputKey"]] = {
                    "type": field["outputKeyType"],
                    "description": field["outputDescription"]
                }

            return output_fields
        except (ValueError, TypeError):
            return default

    def parse_literal(self, value: str, default: Any) -> Any:
        """
        Parse a string value into a Python object.
        
        Args:
        - value: The string value to parse
        - default: The default value to return if parsing fails
        
        Returns:
        - The parsed Python object or the default value
        """
        try:
            # Handle type references in the string
            # Regex to convert Python type strings like "<class 'int'>" into just "int"
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            # Adds quotes around type values in JSON-like strings. e.g. {"type": int} -> {"type": "int"}
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError):
            # If literal_eval fails, check if it's a comma-separated or space-separated string
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            elif ' ' in value:
                return value.split()
            return default

    async def process_document(self, document: Dict, search_string: str, column_names: List[str], history: List) -> tuple[Dict, Dict[str, int]]:
        """
        Process a single document asynchronously.
        
        Args:
        - document: Document to process
        - search_string: String to search for
        - column_names: List of column names to use for content
        - history: Chat history for context
        
        Returns:
        - Tuple containing:
            - Processed document with results
            - Dictionary with token usage statistics
        """
        if not column_names:
            input_content = ' '.join(str(value) for value in document.values() if value is not None)
        else:
            input_content = ' '.join(f"{col}: {document.get(col, '')}" for col in column_names)
        
        try:
            with get_openai_callback() as cb:
                try:
                    result = await self.model.ainvoke({
                        "input": input_content, 
                        "search_string": search_string, 
                        "chat_history": history
                    })
                    
                    tokens = {
                        "prompt_tokens": cb.prompt_tokens,
                        "completion_tokens": cb.completion_tokens,
                        "total_tokens": cb.total_tokens,
                        "total_cost": cb.total_cost
                    }
                except Exception as api_error:
                    # Check for common API errors
                    error_msg = str(api_error).lower()
                    if "rate limit" in error_msg:
                        print(f"Rate limit exceeded. Consider increasing delay_range. Error: {api_error}")
                    elif "timeout" in error_msg:
                        print(f"Request timed out. Network or server may be slow. Error: {api_error}")
                    elif "context length" in error_msg:
                        print(f"Input too long for model context window. Error: {api_error}")
                    else:
                        print(f"API error processing document: {api_error}")
                    raise  # Re-raise to be caught by outer try-except
            
            dict_data = {key: getattr(result, key) for key in self.fields.keys()}
            dict_data.update(document)
            return dict_data, tokens
        except Exception as e:
            doc_id = document.get('ID') or document.get('id', 'unknown')
            print(f"Error processing document ID {doc_id}: {str(e)}")
            return None, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}

    @retry(tries=6, delay=2, backoff=1.5, jitter=(1, 3), max_delay=20)
    async def process_with_retry(self, document: Dict, search_string: str, column_names: List[str], history: List) -> tuple[Optional[Dict], Optional[Dict[str, int]]]:
        """
        Process a document with retry decorator for rate limits.
        The retry decorator will:
        - Try up to 3 times (tries=3)
        - Start with 2 second delay (delay=2)
        - Double the delay on each retry (backoff=2)
        - Add random jitter between 1-2 seconds (jitter=(1,2))
        """
        try:
            result, tokens = await self.process_document(document, search_string, column_names, history)
            return result, tokens
        except Exception as e:
            error_msg = str(e).lower()
            if "rate limit" in error_msg:
                raise  # Retry will handle this
            return None, None

    async def process_batch(self, batch: List[Dict], search_strings: List[str], column_names: List[str], history: List, semaphore: asyncio.Semaphore) -> tuple[List[Dict], Dict[str, int], int]:
        """
        Process a batch of documents asynchronously with controlled concurrency.
        """
        results = []
        failed_count = 0
        failed_documents=[]
        batch_tokens = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0.0
        }
        
        total_attempts = len(batch) * len(search_strings)
        processed = 0
        
        print(f"\nProcessing batch of {len(batch)} documents with ({total_attempts} total attempts)")
        
        async def process_with_semaphore(document, search_string):
            doc_id = document.get('ID') or document.get('id', 'unknown')
            async with semaphore:
                try:
                    result, tokens = await self.process_with_retry(document, search_string, column_names, history)
                    if result is not None and tokens is not None:
                        return result, tokens, None, doc_id
                    return None, None, "Null result from retry", doc_id
                except Exception as e:
                    return None, None, str(e), doc_id

        # Create tasks for all document-search string combinations
        tasks = []
        for document in batch:
            for search_string in search_strings:
                tasks.append(process_with_semaphore(document, search_string))
        
        # Process all tasks concurrently
        for future in asyncio.as_completed(tasks):
            try:
                result, tokens, error, doc_id = await future
                processed += 1
                
                if error:
                    print(f"Error processing document ID {doc_id}: {error}")
                    failed_count += 1
                    doc_index = processed % len(batch)
                    search_index = (processed // len(batch)) % len(search_strings)
                    failed_documents.append((batch[doc_index], search_strings[search_index]))
                elif result is not None and tokens is not None:
                    results.append(result)
                    # Accumulate token usage
                    for key in batch_tokens:
                        batch_tokens[key] += tokens[key]
                else:
                    print(f"Warning: Processing failed for document ID {doc_id}")
                    failed_count += 1
                
                remaining = total_attempts - processed
                print(f"Progress: {processed}/{total_attempts} attempts completed ({(processed/total_attempts)*100:.1f}%)")
                print(f"Records processed: {processed}, remaining: {remaining}")
            except Exception as e:
                print(f"Task execution error: {e}")
                failed_count += 1
                processed += 1
        
        print(f"Batch complete: {len(results)}/{total_attempts} successful, {failed_count} failed")
        return results, batch_tokens, failed_count , failed_documents

    
    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Synchronous wrapper for execute_async method.
        Handles both notebook and regular Python environments.
        """
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            # If there is no event loop, create one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        if loop.is_running():
            # We're in a notebook or other environment with a running event loop
            import nest_asyncio
            nest_asyncio.apply()
        
        return loop.run_until_complete(self.execute_async(input, metadata))
    async def execute_async(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the document checker on the input data with parallel batch processing.
        
        Args:
        - input: The input content to check
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of documents to process (optional)
            - search_string: String to search for in the documents
            - column_names: String representation of list of column names to use for content
            - batch_size: Number of documents to group together for batch processing (optional)
            - max_concurrent_batches: Maximum number of batches to process concurrently (optional)
        
        Returns:
        - Dictionary containing the results and metadata
        """
        history = metadata.get("chat_history", [])
        crawls = self.parse_literal(metadata.get("data", "None"), None)
    
    
        if crawls:
            search_strings = self.parse_literal(metadata.get("search_string", "[]"), [])
            column_names = self.parse_literal(metadata.get("column_names", "[]"), [])
            batch_size = ast.literal_eval(metadata.get("batch_size", "5")) 
            max_concurrent_batches = ast.literal_eval(metadata.get("max_concurrent_batches", "1"))
            llm_semaphore = asyncio.Semaphore(max(1, batch_size))
            
            response = []
            total_iterations = len(crawls)
            
            # Initialize token counters
            total_tokens = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0.0
            }
            
            # Create batches
            batches = [crawls[i:i + batch_size] for i in range(0, len(crawls), batch_size)]
            
            total_failed = 0
            total_records = len(crawls) * len(search_strings)
            total_processed = 0
            with tqdm(total=total_iterations, desc="Processing documents") as pbar:
                # Create a semaphore to limit concurrent batch processing
                batch_semaphore = asyncio.Semaphore(max_concurrent_batches)
                
                async def process_batch_with_semaphore(batch):
                    async with batch_semaphore:
                        return await self.process_batch(batch, search_strings, column_names, history, llm_semaphore)
                
                # Create tasks with semaphore control
                batch_tasks = [process_batch_with_semaphore(batch) for batch in batches]
                
                # Process batches with controlled concurrency
                failed_documents=[]
                for batch_future in asyncio.as_completed(batch_tasks):
                    try:
                        results, batch_tokens, failed_count , failed_document= await batch_future
                        
                        response.extend(results)
                        total_failed += failed_count
                        failed_documents+=failed_document
                        
                        # Accumulate token usage from this batch
                        for key in total_tokens:
                            total_tokens[key] += batch_tokens[key]
                        
                        # Update progress bar for both successful and failed documents
                        batch_processed = len(results) + failed_count
                        pbar.update(batch_processed)
                        total_processed += batch_processed
                        print(f"Overall records processed: {total_processed}, remaining: {total_records - total_processed}")
                    except Exception as e:
                        print(f"Error processing batch: {e}")
                        total_failed += batch_size * len(search_strings)
                        pbar.update(batch_size)
                        total_processed += batch_size * len(search_strings)
                        print(f"Overall records processed: {total_processed}, remaining: {total_records - total_processed}")
                        continue
                
            print(f"\nProcessing complete:")
            print(f"Total documents: {total_iterations}")
            print(f"Successfully processed: {len(response)}")
            print(f"Failed to process: {total_failed}")
            print(f'Failed documents : {failed_documents}')
            del failed_documents

            meta_info = total_tokens

            processed_ids = {doc.get('ID') for doc in response if 'ID' in doc}
            original_ids = {doc.get('ID') for doc in crawls if 'ID' in doc}
            missing_ids = original_ids - processed_ids
        
            # Prepare documents with missing IDs for reprocessing
            reprocess_docs = [doc for doc in crawls if 'ID' in doc and doc['ID'] in missing_ids]
            max_retries = 3
            while reprocess_docs and max_retries:
                print(f"\nFound {len(missing_ids)} missing IDs. Reprocessing these documents...")

                # Create batches for reprocessing
                reprocess_batches = [reprocess_docs[i:i + batch_size] for i in range(0, len(reprocess_docs), batch_size)]

                # Process the batches of missing documents
                for batch in reprocess_batches:
                    try:
                        results, batch_tokens, failed_count, failed_reprocess = await self.process_batch(
                            batch, search_strings, column_names, history, llm_semaphore
                        )

                        response.extend(results)
                        total_failed = total_failed - len(results) + failed_count

                        # Update token counters
                        for key in total_tokens:
                            total_tokens[key] += batch_tokens[key]

                        print(f"Reprocessed batch: {len(results)} successful, {failed_count} failed")

                        if failed_reprocess:
                            print(f"Some documents still failed after reprocessing: {len(failed_reprocess)}")
                    except Exception as e:
                        print(f"Error reprocessing batch: {e}")

                del reprocess_batches

                # Check for any remaining missing IDs after reprocessing
                processed_ids = {doc.get('ID') for doc in response if 'ID' in doc}
                missing_ids = original_ids - processed_ids
                reprocess_docs = [doc for doc in crawls if 'ID' in doc and doc['ID'] in missing_ids]

                if reprocess_docs:
                    print(f"IDs still missing after reprocessing: {reprocess_docs}")
                max_retries -= 1
                if max_retries == 0:
                    print("Max retries reached. Stopping reprocessing.")
                    break

            del reprocess_docs, crawls
                        
            result = {
                "success": True,
                "message": str(response),
                "metainfo": meta_info
            }

            return result
        else:
            # Handle single document case
            search_string = metadata.get("search_string", '')
            with get_openai_callback() as cb:
                response = await self.model.ainvoke({"input": input, "search_string": search_string, "chat_history": history})
            
            dict_data = {key: getattr(response, key) for key in self.fields.keys()}
            
            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost
            }

            result = {
                "success": True,
                "message": str(dict_data),
                "metainfo": meta_info
            }

            return result

