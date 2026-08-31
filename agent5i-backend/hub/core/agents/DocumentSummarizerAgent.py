# This is a sample file to help create agents.

"""
Module Name: DocumentSummarizerAgent.py
Description: This module contains the DocumentSummarizerAgent class.
"""

import ast
import copy
import re
import asyncio
import nest_asyncio
from typing import List, Dict, Any, Optional
from tqdm import tqdm
from retry import retry
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import Field, create_model
from langchain_community.callbacks import get_openai_callback

# Load LLM model instance
from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.DocumentSummarizerAgent import (
    SYSTEM_PROMPT
)

from hub.core.llm.base import get_llm_instance

class DocumentSummarizerAgent:
    """
    class for DocumentSummarizerAgent
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o")
        else:
            self.model_name = metadata.get("model", "gpt-4o")
        self.temperature = metadata.get("temperature", 0.7)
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

        # Field used to determine the Class
        self.class_field = metadata.get("class_field", "Note_NL_Classification")
        
        # Field used to determine the source
        self.source_field = metadata.get("source_field", "Source Name")

        # Keys for accessing prompt and columns in config
        self.prompt_key = metadata.get("prompt_key", "summary_prompt")
        self.columns_key = metadata.get("columns_key", "required_columns")
        
        # Mapping of source types to prompts and required columns
        self.source_prompts = self.parse_literal(metadata.get("source_prompts", 
        {
            "Note": {
                "ClinicalTrials": {
                    "required_columns": {},
                    "summary_prompt": "Focus on extracting key clinical trial information including trial phase, study design, endpoints, and results if available."
                },
                "Others": {
                    "required_columns": {},
                    "summary_prompt": "Provide a comprehensive summary focusing on key findings, methodology, and conclusions."
                }
            },
            "NewsLetter": {
                "ClinicalTrials": {
                    "required_columns": {},
                    "summary_prompt": "Summarize the newsletter content with emphasis on clinical trial updates, developments, and industry implications."
                },
                "Others": {
                    "required_columns": {},
                    "summary_prompt": "Create a concise summary highlighting key updates, announcements, and industry developments."
                }
            }
        }), {})

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature

        self.tools = []
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)

        self.MEMORY_KEY = "chat_history"
        
        # Format system prompt
        default_instructions = "Provide a comprehensive summary of the document."
        self.SUMMARIZER_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT.format(instructions=default_instructions))
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.SUMMARIZER_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "{input}")
            ]
        )

        self.MetadataModel = self.create_pydantic_model()
        self.llm_with_structure = self.llm.with_structured_output(self.MetadataModel)

        self.model = self.prompt | self.llm_with_structure

    def parse_prompt(self, metadata: Dict[str, Any], prompt) -> str:
        """
        Parse and format the system prompt from metadata, incorporating rules and source-specific instructions.
        
        Args:
        - metadata: The metadata to parse
        - prompt: The base prompt template to format
        
        Returns:
        - The formatted system prompt with rules and instructions
        """
        # Parse rules from metadata
        rules = self.parse_literal(metadata.get("rules", "[]"), [])
        
        # Add rules to the prompt
        for rule in rules:
            prompt += f"\n{rule['rulename']}: {rule['ruleDescription']}"
        
        # Parse any additional instructions from metadata
        additional_instructions = metadata.get("additional_instructions", "")
        if additional_instructions:
            prompt += f"\n\nAdditional Instructions:\n{additional_instructions}"
        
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
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError):
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            elif ' ' in value:
                return value.split()
            return default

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


    async def process_document(self, document: Dict, column_names: List[str], history: List, metadata: Dict[str, Any]) -> tuple[Optional[Dict], Dict[str, int]]:
        """
        Process a single document asynchronously.
        
        Args:
        - document: Document to process
        - column_names: List of column names to use for content
        - history: Chat history for context
        - metadata: Additional metadata for processing
        
        Returns:
        - Tuple containing:
            - Processed document with results
            - Dictionary with token usage statistics
        """
        try:
            # Get document class and source
            doc_class = document.get(self.class_field, 'None')
            doc_source = document.get(self.source_field, 'Others')
            
            # Get configurations with fallbacks
            if doc_class not in self.source_prompts:
                doc_class = "Others"
            
            class_config = self.source_prompts.get(doc_class, self.source_prompts.get("Others", {}))
            config = class_config.get(doc_source, class_config.get("Others", {}))
            
            # Get prompt and columns
            instructions = config.get(self.prompt_key, '')
            required_cols = config.get(self.columns_key, {})
            
            # Prepare input content
            if required_cols:
                input_content = ' '.join(f"{col}: {document.get(col, '')} \n" for col in required_cols)
            elif column_names:
                input_content = ' '.join(f"{col}: {document.get(col, '')} \n" for col in column_names)
            else:
                input_content = ' '.join(f"{col}: {value}" for col, value in document.items() if value is not None)

            # Format prompt and create model
            formatted_prompt = self.parse_prompt(metadata, SYSTEM_PROMPT.format(instructions=instructions))
            current_prompt = ChatPromptTemplate.from_messages([
                ("system", formatted_prompt),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "{input}")
            ])
            current_model = current_prompt | self.llm_with_structure
            
            with get_openai_callback() as cb:
                try:
                    result = await current_model.ainvoke({
                        "input": input_content,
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
    async def process_with_retry(self, document: Dict, column_names: List[str], history: List, metadata: Dict[str, Any]) -> tuple[Optional[Dict], Optional[Dict[str, int]]]:
        """
        Process a document with retry decorator for rate limits.
        The retry decorator will:
        - Try up to 6 times (tries=6)
        - Start with 2 second delay (delay=2)
        - Increase delay by 1.5x on each retry (backoff=1.5)
        - Add random jitter between 1-3 seconds (jitter=(1,3))
        - Maximum delay of 20 seconds (max_delay=20)
        """
        try:
            result, tokens = await self.process_document(document, column_names, history, metadata)
            return result, tokens
        except Exception as e:
            error_msg = str(e).lower()
            if "rate limit" in error_msg:
                raise  # Retry will handle this
            return None, None

    async def process_batch(self, batch: List[Dict], column_names: List[str], history: List, metadata: Dict[str, Any], llm_semaphore: asyncio.Semaphore) -> tuple[List[Dict], Dict[str, int], int]:
        """
        Process a batch of documents asynchronously with controlled concurrency.
        """
        results = []
        failed_count = 0
        batch_tokens = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0.0
        }
        
        total_attempts = len(batch)
        processed = 0
        
        print(f"\nProcessing batch of {len(batch)} documents")
        
        async def process_with_semaphore(document):
            doc_id = document.get('ID') or document.get('id', 'unknown')
            async with llm_semaphore:
                try:
                    result, tokens = await self.process_with_retry(document, column_names, history, metadata)
                    if result is not None and tokens is not None:
                        return result, tokens, None, doc_id
                    return None, None, "Null result from retry", doc_id
                except Exception as e:
                    return None, None, str(e), doc_id

        # Create tasks for all documents
        tasks = [process_with_semaphore(document) for document in batch]
        
        # Process all tasks concurrently
        for future in asyncio.as_completed(tasks):
            try:
                result, tokens, error, doc_id = await future
                processed += 1
                
                if error:
                    print(f"Error processing document ID {doc_id}: {error}")
                    failed_count += 1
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
        return results, batch_tokens, failed_count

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
            nest_asyncio.apply()
        
        return loop.run_until_complete(self.execute_async(input, metadata))

    async def execute_async(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the document summarizer on the input data asynchronously.
        
        Args:
        - input: The input content to summarize
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of documents to process (optional)
            - column_names: String representation of list of column names to use for content
            - check_fields: List of field names to check from the previous agent's results
            - batch_size: Number of documents to process in each batch (optional)
        
        Returns:
        - Dictionary containing the results and metadata
        """
        history = metadata.get("chat_history", [])
        crawls = self.parse_literal(metadata.get("data", "None"), None)

        if crawls:
            column_names = self.parse_literal(metadata.get("column_names", "[]"), [])
            check_fields = self.parse_literal(metadata.get("check_fields", "[]"), [])
            batch_size = ast.literal_eval(metadata.get("batch_size", "5"))  # Default batch size of 5
            max_concurrent_batches = int(metadata.get("max_concurrent_batches", "1"))  # Default 1 concurrent batches
            llm_semaphore = asyncio.Semaphore(max(1, batch_size))
            
            # Pre-filter documents that pass checks
            passing_docs = [doc for doc in crawls if all(doc.get(field, 'false').lower() == 'true' for field in check_fields)]
            total_iterations = len(passing_docs) if passing_docs else len(crawls)
            
            response = []
            
            # Initialize token counters
            total_tokens = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0.0
            }
            
            # Create batches from passing documents
            batches = [passing_docs[i:i + batch_size] for i in range(0, len(passing_docs), batch_size)] if passing_docs else [[]]
            
            total_failed = 0
            total_processed = 0
            with tqdm(total=total_iterations, desc="Summarizing documents") as pbar:
                if passing_docs:
                    # Process batches concurrently with a limit
                    semaphore = asyncio.Semaphore(max_concurrent_batches)
                    
                    async def process_batch_with_semaphore(batch):
                        async with semaphore:
                            return await self.process_batch(batch, column_names, history, metadata, llm_semaphore)
                    
                    # Create tasks for all batches
                    batch_tasks = [process_batch_with_semaphore(batch) for batch in batches]
                    
                    # Process batches concurrently
                    for batch_future in asyncio.as_completed(batch_tasks):
                        try:
                            results, batch_tokens, failed_count = await batch_future
                            
                            response.extend(results)
                            total_failed += failed_count
                            
                            # Accumulate token usage from this batch
                            for key in total_tokens:
                                total_tokens[key] += batch_tokens[key]
                            
                            # Update progress bar for both successful and failed documents
                            batch_processed = len(results) + failed_count
                            pbar.update(batch_processed)
                            total_processed += batch_processed
                            print(f"Overall records processed: {total_processed}, remaining: {total_iterations - total_processed}")
                        except Exception as e:
                            print(f"Error processing batch: {e}")
                            total_failed += batch_size
                            pbar.update(batch_size)
                            total_processed += batch_size
                            print(f"Overall records processed: {total_processed}, remaining: {total_iterations - total_processed}")
                            continue
                
                # Add non-passing documents to response without summarization
                non_passing = [doc for doc in crawls if doc not in passing_docs]
                del crawls
                if non_passing:
                    print(f"\nSkipping summarization for {len(non_passing)} documents that did not pass previous checks")
                    for document in non_passing:
                        dict_data = {}
                        for field_name, field_info in self.fields.items():
                            if field_info['type'] == str and ('summary' in field_name.lower()):
                                dict_data[field_name] = "Document did not pass previous agent's checks."
                            else:
                                dict_data[field_name] = "None"
                        dict_data.update(document)
                        response.append(dict_data)
                        if not passing_docs:  # Only update progress if no docs passed checks
                            pbar.update(1)
                    del non_passing
            
            print(f"\nProcessing complete:")
            print(f"Total documents: {total_iterations}")
            print(f"Successfully processed: {len(response)}")
            print(f"Failed to process: {total_failed}")
            
            meta_info = total_tokens

            processed_ids = {doc.get('ID') for doc in response if 'ID' in doc}
            original_ids = {doc.get('ID') for doc in passing_docs if 'ID' in doc}
            missing_ids = original_ids - processed_ids
        
            # Prepare documents with missing IDs for reprocessing
            print(f'processed_ids:{processed_ids}')
            print(f'original ids:{original_ids}')
            reprocess_docs = [doc for doc in passing_docs if 'ID' in doc and doc['ID'] in missing_ids]
            max_reprocess_retries = 10
            while reprocess_docs and max_reprocess_retries:
                print(f"\nFound {len(missing_ids)} missing IDs. Reprocessing these documents...")

                # Create batches for reprocessing
                reprocess_batches = [reprocess_docs[i:i + batch_size] for i in range(0, len(reprocess_docs), batch_size)] if reprocess_docs else [[]]

                # Process the batches of missing documents
                batch_tasks = [process_batch_with_semaphore(batch) for batch in reprocess_batches]
                del reprocess_batches

                for batch_future in asyncio.as_completed(batch_tasks):
                    try:
                        results, batch_tokens, failed_count = await batch_future

                        response.extend(results)
                        total_failed = total_failed - len(results) + failed_count

                        # Accumulate token usage from this batch
                        for key in total_tokens:
                            total_tokens[key] += batch_tokens[key]

                    except Exception as e:
                        print(f"Error processing batch: {e}")
                        total_failed += batch_size

                del batch_tasks

                # Check for any remaining missing IDs after reprocessing
                processed_ids = {doc.get('ID') for doc in response if 'ID' in doc}
                missing_ids = original_ids - processed_ids
                reprocess_docs = [doc for doc in passing_docs if 'ID' in doc and doc['ID'] in missing_ids]

                if reprocess_docs:
                    print(f"IDs still missing after reprocessing: {reprocess_docs}")

                max_reprocess_retries -= 1

            del reprocess_docs, passing_docs
                         
            
            result = {
                "success": True,
                "message": str(response),
                "metainfo": meta_info
            }

            return result
        else:
            # Handle single document case
            with get_openai_callback() as cb:
                response = await self.model.ainvoke({"input": input, "chat_history": history})
            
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
