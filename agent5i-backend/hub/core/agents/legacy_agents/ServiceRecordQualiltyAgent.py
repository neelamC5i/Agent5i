"""
Module Name: ServiceRecordQualityAgent.py
Description: Agent for classifying diagnostic text from service records using business rules and LLM.
"""

import os
import re
import ast
import json
import pandas as pd
import asyncio
import time
from io import StringIO
from typing import Dict, Any, List, Optional
from tqdm import tqdm
from retry import retry
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.pydantic_v1 import Field, create_model
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance


class ServiceRecordQualityAgent:
    """
    Class for the ServiceRecordQualityAgent.
    Classifies diagnostic text from service records using business rules and LLM.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        self.model_name = metadata.get("model", "gpt-4o")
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
        
        # Configure LLM
        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        self.MEMORY_KEY = "chat_history"
        
        # Default system prompt
        self.SYSTEM_PROMPT = """
        You are an experienced Quality Control Analyst evaluating service records.
        
        Please analyze the diagnostic text and classify it as either "Compliant" or "Non-Compliant" 
        based on whether it provides clear, specific technical details about what was diagnosed.
        
        Provide your response in this format:
        Classification: [Compliant/Non-Compliant]
        Confidence Score: [0-1]
        Explanation: [brief explanation of your decision]
        """
        
        # Create the prompt template
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.SYSTEM_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Diagnostic Text: {input}"),
            ]
        )
        
        # Create Pydantic model for structured output
        self.ClassificationModel = create_model(
            'ClassificationResult',
            classification=(str, Field(description="Classification result: 'Compliant' or 'Non-Compliant'")),
            probability=(float, Field(description="Confidence score between 0 and 1")),
            explanation=(str, Field(description="Brief explanation for the classification decision")),
            diagnostic=(str, Field(description="Diagnostic category or rule applied"))
        )
        
        self.llm_with_structure = self.llm.with_structured_output(self.ClassificationModel)
        self.model = self.prompt | self.llm_with_structure
        
        # Default configuration
        self.default_config = {
            "columns": {
                "cleaned_resolution_column": "Resolution",
                "cleaned_diagnostic_column": "Diagnostics",
                "cleaned_service_type_column": "Service_Type",
                "cleaned_order_status_column": "Order_Status",
                "case_description_column": "Case_Description",
                "case_subject_column": "Case_Subject",
                "modality_column": "Modality",
                "count_of_work_orders_column": "Count_of_Work_Orders"
            },
            "patterns": {
                "cleaned_resolution_column": r'WO-\d+\s*:\s*AN\d+\s*:',
                "cleaned_diagnostic_column": r'WO-\d+\s*:\s*AN\d+\s*:',
                "cleaned_service_type_column": r'WO-\d+\s*:\s*AN\d+\s*:',
                "cleaned_order_status_column": r'WO-\d+\s*:\s*AN\d+\s*:'
            },
            "compliance_keywords": [
                "replaced", "calibrated", "verified", "tested", "checked", 
                "installed", "adjusted", "repaired", "serviced", "reset",
                "updated firmware", "no issue found", "nif", "rma"
            ],
            "fco_pattern": r"fco[\s-]*\d+"
        }
        
        # Load config from metadata if available
        self.config = metadata.get("config", self.default_config)
        
        # Compile FCO pattern
        self.fco_pattern = re.compile(self.config["fco_pattern"], re.IGNORECASE)
        self.compliance_keywords = self.config["compliance_keywords"]

    def parse_literal(self, value: str, default: Any) -> Any:
        """Parse a string value into a Python object."""
        try:
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError):
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            elif ' ' in value:
                return value.split()
            return default

    def remove_wo_pattern(self, dataframe: pd.DataFrame, text_column: str, pattern: str = r'WO-\d+\s*:\s*AN\d+\s*:') -> pd.Series:
        """Removes a specified pattern from a text column and returns a cleaned Series."""
        cleaned_series = dataframe[text_column].apply(lambda x: re.sub(pattern, '', x) if isinstance(x, str) else x)
        return cleaned_series

    def prepare_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Prepares the dataframe by adding necessary columns."""
        df_copy = df.copy()
        columns = self.config["columns"]
        patterns = self.config["patterns"]

        # Create result columns if they don't exist
        result_columns = [
            "Diagnostics_Compliance_Classification",
            "Diagnostics_Classification_Explanation",
            "Diagnostics_Probability_v13_2_",
            "Diagnostics_Diagnostic_v13_2_",
        ]

        for col in result_columns:
            if col not in df_copy.columns:
                df_copy[col] = None

        # Create new columns for processed data
        source_columns = [
            "cleaned_resolution_column",
            "cleaned_diagnostic_column",
            "cleaned_service_type_column",
            "cleaned_order_status_column",
        ]

        for col in source_columns:
            if columns[col] in df_copy.columns:
                new_col = f"processed_{col}"
                if new_col not in df_copy.columns:
                    df_copy[new_col] = df_copy[columns[col]]

                # Process columns to remove WO patterns
                df_copy[f"processed_{columns[col]}"] = self.remove_wo_pattern(
                    df_copy, columns[col], pattern=patterns[col]
                )
            else:
                # Create empty column
                new_col = f"processed_{col}"
                if new_col not in df_copy.columns:
                    df_copy[new_col] = None

        # Map processed columns to more intuitive names
        df_copy["processed_Resolution"] = df_copy[f"processed_{columns['cleaned_resolution_column']}"]
        df_copy["processed_Diagnostics"] = df_copy[f"processed_{columns['cleaned_diagnostic_column']}"]
        df_copy["processed_Service_Type"] = df_copy[f"processed_{columns['cleaned_service_type_column']}"]
        df_copy["processed_Order_Status"] = df_copy[f"processed_{columns['cleaned_order_status_column']}"]

        return df_copy

    def is_compliant_keyword_present(self, text: str) -> bool:
        """Checks if any compliance keywords are present in the text or if FCO pattern is found."""
        if not text:
            return False
        text_lower = text.lower()
        return any(keyword.lower() in text_lower for keyword in self.compliance_keywords) or bool(self.fco_pattern.search(text))

    def check_special_case_compliance(self, row: pd.Series, dataframe: pd.DataFrame, 
                                      resolution_text: Optional[str] = None,
                                      diagnostic_text: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Check for special cases that would be marked compliant according to business rules."""
        columns = self.config["columns"]
        
        cleaned_service_type_column = columns.get('cleaned_service_type_column')
        count_of_work_orders_column = columns.get('count_of_work_orders_column')
        cleaned_order_status_column = columns.get('cleaned_order_status_column')
        cleaned_resolution_column = columns.get('cleaned_resolution_column')
        case_description_column = columns.get('case_description_column')
        case_subject_column = columns.get('case_subject_column')
        modality_column = columns.get('modality_column')
        
        # Rule 1: Material only service type with single WO
        if cleaned_service_type_column in dataframe.columns and count_of_work_orders_column in dataframe.columns:
            if row[cleaned_service_type_column] == 'Material Only' and row[count_of_work_orders_column] == 1:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to Material only service type with single WO",
                    "diagnostic": "Material only rule"
                }

        # Rule 2: Subcontractor Service with single WO
        if cleaned_service_type_column in dataframe.columns and count_of_work_orders_column in dataframe.columns:
            if row[cleaned_service_type_column] == 'Subcontractor Service' and row[count_of_work_orders_column] == 1:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to Subcontractor Service with single WO",
                    "diagnostic": "Subcontractor rule"
                }

        # Rule 3: Zero or cancelled WOs
        if count_of_work_orders_column in dataframe.columns:
            if row[count_of_work_orders_column] == 0:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to zero work orders",
                    "diagnostic": "Zero WOs rule"
                }

        # Rule 4: Canceled WOs
        if isinstance(row[cleaned_order_status_column], str):
            # Proceed with split if the value is a string
            if all(status == 'Canceled' for status in row[cleaned_order_status_column].split('\n')):
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to canceled status and empty resolution",
                    "diagnostic": "Canceled status with empty resolution"
                }
            else:
                # Handle the case where it's not a string (e.g., NaN or a float)
                if row[cleaned_order_status_column] == 'Canceled':
                    return {
                        "classification": "Compliant",
                        "probability": 1.0,
                        "explanation": "Compliant due to canceled status and empty resolution",
                        "diagnostic": "Canceled status with empty resolution"
                    }

        # ... Additional rules would go here, following the same pattern
        
        # Rule 15: Empty diagnostic text handling
        if pd.isna(diagnostic_text) or diagnostic_text == "":
            if resolution_text:
                if isinstance(resolution_text, str):
                    if self.is_compliant_keyword_present(resolution_text):
                        return {
                            "classification": "Compliant",
                            "probability": 1.0,
                            "explanation": "Resolution contains compliant keywords or FCO reference",
                            "diagnostic": "Resolution checked"
                        }
                    if len(resolution_text.split()) < 3:
                        return {
                            "classification": "Non-Compliant",
                            "probability": 0.0,
                            "explanation": "Diagnostic text too brief",
                            "diagnostic": "Too short"
                        }
            else:
                return {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": "Empty resolution text and no diagnostic provided",
                    "diagnostic": "No diagnostic"
                }

        # Process non-empty resolution text
        if diagnostic_text:
            diagnostic_text = str(diagnostic_text).strip()
            if len(diagnostic_text.split()) < 3:
                return {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": "Resolution text too brief",
                    "diagnostic": "Too short"
                }

            if self.is_compliant_keyword_present(diagnostic_text):
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Contains compliant keywords or FCO reference",
                    "diagnostic": "Keyword match"
                }

        return None

    @retry(tries=6, delay=2, backoff=1.5, jitter=(1, 3), max_delay=20)
    async def classify_text(self, text: str, history: List = None) -> Dict[str, Any]:
        """Classify text using the LLM with retry for rate limits."""
        if not history:
            history = []
            
        try:
            with get_openai_callback() as cb:
                try:
                    result = await self.model.ainvoke({
                        "input": text,
                        "chat_history": history
                    })
                    
                    tokens = {
                        "prompt_tokens": cb.prompt_tokens,
                        "completion_tokens": cb.completion_tokens,
                        "total_tokens": cb.total_tokens,
                        "total_cost": cb.total_cost
                    }
                    
                    # Convert to dictionary
                    result_dict = {
                        "classification": result.classification,
                        "probability": result.probability,
                        "explanation": result.explanation,
                        "diagnostic": result.diagnostic
                    }
                    
                    return result_dict, tokens
                    
                except Exception as e:
                    # Log and re-raise exception for retry
                    print(f"API error: {str(e)}")
                    raise
        except Exception as e:
            return {
                "classification": "Non-Compliant",
                "probability": 0.5,
                "explanation": f"Error in classification process: {str(e)}",
                "diagnostic": f"Error: {str(e)}"
            }, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}

    async def process_document(self, document: Dict, history: List, metadata: Dict[str, Any]) -> tuple[Optional[Dict], Dict[str, int]]:
        """Process a single document (row from dataframe)."""
        try:
            # Extract diagnostic and resolution text
            diagnostic_text = document.get("processed_Diagnostics", "")
            resolution_text = document.get("processed_Resolution", "")
            
            # Check for special case compliance
            special_case = self.check_special_case_compliance(document, metadata.get("dataframe", pd.DataFrame()), 
                                                            resolution_text, diagnostic_text)
            
            if special_case:
                # If a business rule applies, use that result
                document["Diagnostics_Compliance_Classification"] = special_case["classification"]
                document["Diagnostics_Classification_Explanation"] = special_case["explanation"]
                document["Diagnostics_Probability_v13_2_"] = special_case["probability"]
                document["Diagnostics_Diagnostic_v13_2_"] = special_case["diagnostic"]
                
                # Return document with minimal token usage
                return document, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}
            
            # If no special case, classify with LLM
            if diagnostic_text:
                result, tokens = await self.classify_text(diagnostic_text, history)
            elif resolution_text:
                result, tokens = await self.classify_text(resolution_text, history)
            else:
                # No text to classify
                result = {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": "No diagnostic or resolution text provided",
                    "diagnostic": "No text"
                }
                tokens = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}
            
            # Add results to document
            document["Diagnostics_Compliance_Classification"] = result["classification"]
            document["Diagnostics_Classification_Explanation"] = result["explanation"]
            document["Diagnostics_Probability_v13_2_"] = result["probability"]
            document["Diagnostics_Diagnostic_v13_2_"] = result["diagnostic"]
            
            return document, tokens
            
        except Exception as e:
            print(f"Error processing document: {str(e)}")
            return None, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}

    async def process_batch(self, batch: List[Dict], history: List, metadata: Dict[str, Any]) -> tuple[List[Dict], Dict[str, int], int]:
        """Process a batch of documents with controlled concurrency."""
        results = []
        failed_count = 0
        batch_tokens = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0.0
        }
        
        total = len(batch)
        processed = 0
        semaphore = asyncio.Semaphore(3)  # Limit concurrent API calls to 3
        
        print(f"\nProcessing batch of {len(batch)} documents")
        
        async def process_with_semaphore(document):
            async with semaphore:
                return await self.process_document(document, history, metadata)
                
        # Process all documents in the batch
        for document in tqdm(batch, desc="Processing records"):
            try:
                result, tokens = await process_with_semaphore(document)
                if result:
                    results.append(result)
                    # Accumulate token usage
                    for key in batch_tokens:
                        batch_tokens[key] += tokens[key]
                else:
                    failed_count += 1
                processed += 1
            except Exception as e:
                print(f"Error processing document: {str(e)}")
                failed_count += 1
                processed += 1
        
        print(f"Batch complete: {len(results)}/{total} successful, {failed_count} failed")
        return results, batch_tokens, failed_count

    def load_csv_from_input(self, input_string: str) -> pd.DataFrame:
        """Load CSV data from a string input."""
        try:
            # Try to interpret as file path first
            if os.path.exists(input_string):
                return pd.read_csv(input_string, encoding='latin1')
            
            # If not a file path, try as CSV content
            return pd.read_csv(StringIO(input_string), encoding='latin1')
            
        except Exception as e:
            print(f"Error loading CSV: {str(e)}")
            return pd.DataFrame()
    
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
            # In notebook environment
            import nest_asyncio
            nest_asyncio.apply()
        
        return loop.run_until_complete(self.execute_async(input, metadata))

    async def execute_async(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the service record classifier on the input data asynchronously.
        
        Args:
            input: CSV file path or raw CSV data
            metadata: Additional configuration options
        
        Returns:
            Dictionary containing results and metadata
        """
        history = metadata.get("chat_history", [])
        batch_size = int(metadata.get("batch_size", "10"))
        
        try:
            # Load CSV data
            print("Loading CSV data...")
            df = self.load_csv_from_input(input)
            
            if df.empty:
                return {
                    "success": False, 
                    "message": "Failed to load CSV data", 
                    "metainfo": {"total_tokens": 0}
                }
                
            # Prepare dataframe
            print(f"Preparing dataframe with {len(df)} records...")
            df = self.prepare_dataframe(df)
            
            # Convert dataframe to list of dictionaries
            records = df.to_dict('records')
            
            # Add dataframe to metadata for business rule checks
            metadata["dataframe"] = df
            
            # Create batches
            batches = [records[i:i+batch_size] for i in range(0, len(records), batch_size)]
            
            # Process batches
            all_results = []
            total_tokens = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0.0
            }
            total_failed = 0
            
            start_time = time.time()
            
            for i, batch in enumerate(batches):
                print(f"Processing batch {i+1}/{len(batches)}...")
                results, batch_tokens, failed = await self.process_batch(batch, history, metadata)
                
                all_results.extend(results)
                total_failed += failed
                
                # Accumulate tokens
                for key in total_tokens:
                    total_tokens[key] += batch_tokens[key]
            
            # Calculate processing statistics
            total_time = time.time() - start_time
            minutes = int(total_time // 60)
            seconds = int(total_time % 60)
            
            total_processed = len(all_results)
            compliant = sum(1 for doc in all_results if doc.get("Diagnostics_Compliance_Classification") == "Compliant")
            non_compliant = total_processed - compliant
            
            # Convert results back to dataframe
            result_df = pd.DataFrame(all_results)
            
            # Generate summary
            summary = (
                f"Processing complete in {minutes} minutes {seconds} seconds\n"
                f"Total records processed: {total_processed}/{len(records)}\n"
                f"Compliant records: {compliant} ({compliant/total_processed*100:.1f}%)\n"
                f"Non-compliant records: {non_compliant} ({non_compliant/total_processed*100:.1f}%)\n"
                f"Failed to process: {total_failed}\n"
                f"Total tokens used: {total_tokens['total_tokens']}"
            )
            
            # Return results
            return {
                "success": True,
                "message": result_df.to_csv(index=False),
                "summary": summary,
                "metainfo": total_tokens
            }
            
        except Exception as e:
            print(f"Error executing service record quality check: {str(e)}")
            return {
                "success": False,
                "message": f"Error: {str(e)}",
                "metainfo": {"total_tokens": 0}
            }