"""
Module Name: SRQProblemClassifier.py
Description: Agent for classifying problem description text from service records using business rules and LLM.
"""

import os
import re
import ast
import json
import pandas as pd
import asyncio
import time
from io import StringIO
from datetime import datetime
from typing import Dict, Any, List, Optional
from tqdm import tqdm
from retry import retry
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.pydantic_v1 import Field, create_model
from langchain_community.callbacks import get_openai_callback
from langchain_openai import AzureChatOpenAI
from collections import defaultdict
from hub.core.prompt_hub.SRQProblemDescriptionClassifier import SYSTEM_PROMPT

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)
from hub.core.llm.base import get_llm_instance



class SRQProblemDescriptionClassifier:
    """
    Class for the SRQProblemClassifer.
    Classifies problem description text from service records using business rules and LLM.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.temperature = metadata.get("temperature", 0)
        
        # Parse delay range from metadata or use default (1-2 seconds)
        delay_min = float(metadata.get("delay_min", 1.0))
        delay_max = float(metadata.get("delay_max", 2.0))
        self.delay_range = (delay_min, delay_max)
        self.user_id = metadata.get("user_id","")
        
        # Maximum retries for rate-limited requests
        self.max_retries = int(metadata.get("max_retries", 3))
        # Base delay for exponential backoff (in seconds)
        self.base_delay = float(metadata.get("base_delay", 2.0))
        
        # Configure LLM
        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        # Initialize Azure OpenAI client
        # self.llm=AzureChatOpenAI(
        #             azure_endpoint="",
        #             deployment_name="gpt-4o-mini",
        #             model_name="gpt-4o-mini",
        #             api_key="",
        #         )
        
        self.MEMORY_KEY = "chat_history"
        
        # Default system prompt
        self.SYSTEM_PROMPT = SYSTEM_PROMPT
        # Create the prompt template
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.SYSTEM_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Problem Description:{input}"),
            ]
        )
        
        # Create Pydantic model for structured output
        self.ClassificationModel = create_model(
            'ClassificationResult',
            classification=(str, Field(description="Classification result: 'Compliant' or 'Non-Compliant'")),
            probability=(float, Field(description="Confidence score between 0 and 1")),
            explanation=(str, Field(description="Brief explanation for the classification decision")),
            diagnostic=(str, Field(description="Resolution category or rule applied"))
        )
        
        self.llm_with_structure = self.llm.with_structured_output(self.ClassificationModel)
        self.model = self.prompt | self.llm_with_structure
        
        # Default configuration
        self.default_config = {
            "columns": {
                "prob_column": "Problem_Description_by_Engineer",
                "cleaned_resolution_column": "Resolution",
                "cleaned_diagnostic_column": "Diagnostics",
                "cleaned_service_type_column": "Service_Type",
                "count_of_work_orders_column": "Count_of_Work_Orders",
                "cleaned_order_status_column": "Order_Status",
                "case_description_column": "Case_Description",
                "case_subject_column": "Case_Subject",
                "modality_column": "Modality"
            },
            "patterns": {
                "prob_column": "WO-\\d+\\s*:\\s*AN\\d+\\s*:",
                "cleaned_resolution_column": "WO-\\d+\\s*:\\s*AN\\d+\\s*:",
                "cleaned_diagnostic_column": "WO-\\d+\\s*:\\s*AN\\d+\\s*:",
                "cleaned_service_type_column": "WO-\\d+\\s*:\\s*",
                "cleaned_order_status_column": "WO-\\d+\\s*:\\s*"
            },
            "compliance_keywords": [
                "Sent to bench",
                "bench repair",
                "bench",
                "Reference case",
                "Parts Id",
                "parts",
                "part",
                "Chiller",
                "No diagnostics performed",
                "NEMO",
                "documentation",
                "customer taking responsibility",
                "shipped",
                "inability to contact customer",
                "FCO planners"
            ],
            "fco_pattern": "FCO\\s*\\d{8}"
        }
        
        # Load config from metadata if available
        # self.config = metadata.get("config", self.default_config)
        self.config = self.parse_literal(metadata.get("config", self.default_config),self.default_config)
        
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

    def clean_field_value(self, value: str) -> str:
        """Clean field value by removing extra whitespace and newlines"""
        if not value:
            return 'N/A'
        # Remove any field headers that might have been captured
        value = re.sub(r'(?:Customer Function/Role|Device Use|Expected and Unexpected Results|User Impact|Patient Impact|Current Software Version|How was the device being used\?|Expected and actual behavior of the product):', '', value)
        # Remove newlines and extra whitespace
        cleaned = ' '.join(value.split())
        return cleaned.strip() or 'N/A'

    def process_and_clean_work_orders(self, row: pd.Series, wo_pattern: str, columns: dict) -> str:
        """
        Extracts and cleans work order details from the specified 'Problem_Description_by_Engineer' column.
        
        Args:
            row (pd.Series): A row from the DataFrame.
            wo_pattern (str): Regex pattern to identify work order blocks.
            columns (dict): Dictionary with column names.
            
        Returns:
            str: A cleaned and standardized summary of all extracted work orders.
        """
        try:
            prob_col = columns.get('prob_column', 'Problem_Description_by_Engineer')
            pbm_desc = str(row[prob_col]) if pd.notna(row[prob_col]) else ''
            wo_matches = re.findall(wo_pattern, pbm_desc, re.DOTALL)

            all_cleaned_summaries = []

            for wo in wo_matches:
                # Field regex patterns
                field_patterns = {
                    'Customer Function:': r'Customer Function/Role:\s*([^:\n]*(?:\n[^:\n]+)*?)(?=\n[A-Za-z]|$)',
                    'Device Use:': r'(?:Device Use|How was the device being used\?)\s*[:]*\s*([\s\S]*?)(?=\n(?:[A-Za-z]|$))',
                    'Expected and Unexpected Results:': r'(?:Expected and Unexpected Results|Expected and actual behavior of the product):\s*([^:\n]*(?:\n[^:\n]+)*?)(?=\n[A-Za-z]|$)',
                    'Engineer_Description:': r'(?:Problem Description/Unexpected Results|Problem description by engineer :)\s*(.*?)(?=\n[A-Za-z]|$)',
                    'User_Impact:': r'User Impact:\s*([^:\n]*(?:\n[^:\n]+)*?)(?=\n[A-Za-z]|$)',
                    'Patient_Impact:': r'Patient Impact:\s*([^:\n]*(?:\n[^:\n]+)*?)(?=\n(?:Problem Description|[A-Za-z])|$)',
                    'Software_Version:': r'Current Software Version:\s*([^:\n]*(?:\n[^:\n]+)*?)(?=\n(?:Problem Description|[A-Za-z])|$)',
                }

                field_values = defaultdict(set)

                for std_field, pattern in field_patterns.items():
                    matches = list(re.finditer(pattern, wo, re.DOTALL))
                    if matches:
                        value = self.clean_field_value(matches[-1].group(1))
                        if value.lower() not in ['', 'n/a', 'none', 'unknown']:
                            field_values[std_field].add(value)

                standard_fields = list(field_patterns.keys())
                cleaned_parts = []
                for field in standard_fields:
                    values = field_values[field]
                    if values:
                        value_str = " | ".join(sorted(values))
                        cleaned_parts.append(f"{field} {value_str}")
                    else:
                        cleaned_parts.append(f"{field} N/A")

                all_cleaned_summaries.append(", ".join(cleaned_parts))

            return " | ".join(all_cleaned_summaries)

        except Exception as e:
            return ''

    def is_compliant_keyword_present(self, text: str) -> bool:
        """Checks if any compliance keywords are present in the text or if FCO pattern is found."""
        if not text:
            return False
        text_lower = text.lower()
        return any(keyword.lower() in text_lower for keyword in self.compliance_keywords) or bool(self.fco_pattern.search(text))

    def check_special_case_compliance(self, row: pd.Series, dataframe: pd.DataFrame, 
                                      prob_text: Optional[str] = None) -> Optional[Dict[str, Any]]:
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
            if row[cleaned_service_type_column] == 'Material Only' and row[count_of_work_orders_column] == '1':
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to Material only service type with single WO",
                    "diagnostic": "Material only rule"
                }

        # Rule 2: Subcontractor Service with single WO
        if cleaned_service_type_column in dataframe.columns and count_of_work_orders_column in dataframe.columns:
            if row[cleaned_service_type_column] == 'Subcontractor Service' and row[count_of_work_orders_column] == '1':
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to Subcontractor Service with single WO",
                    "diagnostic": "Subcontractor rule"
                }
                
        # Rule 3: Zero or cancelled WOs
        if count_of_work_orders_column in dataframe.columns:
            if row[count_of_work_orders_column] == '0':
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
                    "explanation": "Compliant due to canceled status",
                    "diagnostic": "Canceled status rule"
                }
        else:
            # Handle the case where it's not a string (e.g., NaN or a float)
            if row[cleaned_order_status_column] == 'Canceled':
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to canceled status",
                    "diagnostic": "Canceled status rule"
                }

        # Rule 5: LOTS in resolution column
        if cleaned_resolution_column in dataframe.columns:
            resolution_text = str(row.get(cleaned_resolution_column, '')).strip()
            resolution_text_lower = resolution_text.lower()
            if 'lots' in resolution_text_lower:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to LOTS found in resolution text",
                    "diagnostic": "LOTS rule"
                }

        # Rule 6: Bench repair with cancelled status
        if cleaned_service_type_column in dataframe.columns and cleaned_order_status_column in dataframe.columns:
            if row[cleaned_service_type_column] == 'Bench Repair' and row[cleaned_order_status_column] == 'Canceled':
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to cancelled bench repair",
                    "diagnostic": "Cancelled bench repair rule"
                }

        # Rule 7: NEMO/Proactive replacement with Material only service type
        if cleaned_service_type_column in row:
            service_type = str(row[cleaned_service_type_column]).strip().lower()
            service_type_parts = service_type.split()
            if all(part == 'material' for part in service_type_parts[::2]) and all(part == 'only' for part in service_type_parts[1::2]) and len(service_type_parts) % 2 == 0:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to Material only service type",
                    "diagnostic": "Material only rule"
                }

        # Rule 8: Parts/Lifecycle/Life solutions/Replacement with Material only service type
        if all(col in dataframe.columns for col in [cleaned_service_type_column, case_description_column, case_subject_column]):
            keywords_rule8 = ['parts', 'lifecycle', 'life solutions', 'replacement']
            case_description = str(row[case_description_column]) + " " + str(row[case_subject_column])
            if row[cleaned_service_type_column] == 'Material only' and not any(service in str(row[cleaned_service_type_column]) for service in ['onsite service', 'remote service']):
                if any(keyword in case_description.lower() for keyword in keywords_rule8):
                    return {
                        "classification": "Compliant",
                        "probability": 1.0,
                        "explanation": "Compliant due to parts/lifecycle keywords with Material only service",
                        "diagnostic": "Parts/Lifecycle rule"
                    }

        # Rule 9: PM & Predictive/Preventative Maintenance in case description/subject
        if case_description_column in dataframe.columns:
            case_description = str(row[case_description_column]).strip()
            case_description_lower = case_description.lower()
            case_description_normalized = case_description_lower.replace('/', ' ').replace('-', ' ')
            if re.search(r'\b(pm|predictive maintenance|preventative maintenance|predictive preventative maintenance)\b', case_description_normalized):
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to PM/Maintenance keywords in case description",
                    "diagnostic": "PM rule"
                }

        # Rule 10: Quote for replacement with no service or cancelled quote
        if all(col in dataframe.columns for col in [case_description_column, cleaned_service_type_column, cleaned_order_status_column]):
            case_description_raw = str(row[case_description_column])
            case_description = case_description_raw.strip().lower()
            if 'quote' in case_description:
                service_type = row[cleaned_service_type_column]
                order_status = row[cleaned_order_status_column]
                if pd.isna(service_type) or service_type == '' or order_status == 'Canceled':
                    free_flow_fields = ['Problem_Description_by_Engineer', 'Diagnostics', 'Resolution']
                    free_flow_fields = [col for col in free_flow_fields if col in dataframe.columns]
                    if not any(str(row[field]).strip() for field in free_flow_fields):
                        return {
                            "classification": "Compliant",
                            "probability": 1.0,
                            "explanation": "Compliant due to canceled quote for replacement with no service provided",
                            "diagnostic": "Quote rule"
                        }

        # Rule 11: CII modality cases
        if modality_column in dataframe.columns or cleaned_service_type_column in dataframe.columns:
            is_cii = (
                modality_column in dataframe.columns
                and pd.notna(row[modality_column])
                and row[modality_column] == 'CII'
            )

            is_material_only = (
                cleaned_service_type_column in dataframe.columns
                and pd.notna(row[cleaned_service_type_column])
                and row[cleaned_service_type_column] == 'Material only'
                and not any(service in str(row[cleaned_service_type_column]).lower()
                            for service in ['onsite service', 'remote service'])
            )

            if is_cii or is_material_only:
                return {
                    "classification": "Compliant",
                    "probability": 1.0,
                    "explanation": "Compliant due to CII modality or pure Material only service type",
                    "diagnostic": "CII/Material only rule"
                }

        # Rule 12: M2M cases filtered via Remote Alert
        if case_subject_column in dataframe.columns and 'Remote Alert:' in str(row[case_subject_column]):
            return {
                "classification": "Compliant",
                "probability": 1.0,
                "explanation": "Compliant due to 'Remote Alert' in Case_Subject",
                "diagnostic": "'Remote Alert' found in Case_Subject"
            }
        
        # Rules for problem text
        if prob_text is not None:
            # Check for empty or missing problem text
            if pd.isna(prob_text) or prob_text == "":
                return {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": "Empty or missing problem text",
                    "diagnostic": "Empty input"
                }

            # Check for extremely short text
            prob_text = str(prob_text).strip()
            word_count = len(prob_text.split())
            if word_count < 3:
                return {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": f"Extremely short text ({word_count} words)",
                    "diagnostic": "Too short"
                }

            # Check for compliance keyword or FCO reference in prob_text
            if self.is_compliant_keyword_present(prob_text):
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
            # Extract problem text
            prob_text = document.get("Cleaned_Problem_Desc", "")
            
            # Check for special case compliance
            special_case = self.check_special_case_compliance(document, metadata.get("dataframe", pd.DataFrame()), prob_text)
            
            if special_case:
                # If a business rule applies, use that result
                document["Problem_Desc_Compliance_Classification"] = special_case["classification"]
                document["Problem_Desc_Classification_Explanation"] = special_case["explanation"]
                # document["Classification_Probability_v8_2_"] = special_case["probability"]
                # document["Classification_Problem_v8_2_"] = special_case["diagnostic"]
                
                # Return document with minimal token usage
                return document, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}
            
            # If no special case, classify with LLM
            if prob_text:
                result, tokens = await self.classify_text(prob_text, history)
            else:
                # No text to classify
                result = {
                    "classification": "Non-Compliant",
                    "probability": 0.0,
                    "explanation": "No problem description text provided",
                    "diagnostic": "No text"
                }
                tokens = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0.0}
            
            # Add results to document
            document["Problem_Desc_Compliance_Classification"] = result["classification"]
            document["Problem_Desc_Classification_Explanation"] = result["explanation"]
            # document["Classification_Probability_v8_2_"] = result["probability"]
            # document["Classification_Problem_v8_2_"] = result["diagnostic"]
            
            # print("############################################################")
            # print("Problem Description Classification:", result["classification"])
            # print("Problem Description Classification Explanation:", result["explanation"])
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

    def prepare_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Prepares the dataframe by adding necessary columns."""
        df_copy = df.copy()
        columns = self.config["columns"]
        patterns = self.config["patterns"]

        # Create result columns if they don't exist
        result_columns = [
            "Problem_Desc_Compliance_Classification",
            "Problem_Desc_Classification_Explanation", 
            # "Classification_Probability_v8_2_",
            # "Classification_Problem_v8_2_"
        ]

        for col in result_columns:
            if col not in df_copy.columns:
                df_copy[col] = None

        # Create new columns for processed data
        source_columns = [
            "prob_column",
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
        df_copy["processed_Problem"] = df_copy[f"processed_{columns['prob_column']}"]
        df_copy["processed_Resolution"] = df_copy[f"processed_{columns['cleaned_resolution_column']}"]
        df_copy["processed_Diagnostics"] = df_copy[f"processed_{columns['cleaned_diagnostic_column']}"]
        df_copy["processed_Service_Type"] = df_copy[f"processed_{columns['cleaned_service_type_column']}"]
        df_copy["processed_Order_Status"] = df_copy[f"processed_{columns['cleaned_order_status_column']}"]

        # Create Cleaned_Problem_Desc column
        df_copy['Cleaned_Problem_Desc'] = df_copy.apply(
            lambda row: self.process_and_clean_work_orders(
                row,
                wo_pattern=r'(WO-\d+\s*:\s*AN\d+.*?)(?=WO-\d+\s*:\s*AN\d+|$)',
                columns=columns),
            axis=1)

        # Ensure CaseNumber column exists
        if 'CaseNumber' not in df_copy.columns:
            df_copy['CaseNumber'] = [f"auto_case_{i}" for i in range(len(df_copy))]

        return df_copy

    def load_csv_from_input(self, input_string: str) -> pd.DataFrame:
        """Load CSV data from a string input."""
        try:
            # Try to interpret as file path first
            if os.path.exists(input_string):
                print(f"Loading CSV from file: {input_string}")
                return pd.read_csv(input_string, encoding='latin1', on_bad_lines='skip')
            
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
        Execute the problem description classifier on the input data asynchronously.
        
        Args:
            input: CSV file path or raw CSV data
            metadata: Additional configuration options
        
        Returns:
            Dictionary containing results and metadata
        """
        time_start = time.time()
        history = metadata.get("chat_history", [])
        batch_size = int(metadata.get("batch_size", "10"))

           
        try:
            
            data_srq=self.parse_literal(metadata.get("data", "None"), None)
            if data_srq:    
                # Load CSV data
                # df = self.load_csv_from_input()
                # print(f"Loaded {len(df)} records from CSV")
                print("Converting input data to DataFrame...")
                df = pd.DataFrame(data_srq)
                print(f"Loaded {len(df)} records from input data")
                if df.empty:
                    return {
                        "success": False, 
                        "message": "Empty input data", 
                        "metainfo": {"total_tokens": 0}
                    }
                
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                output_filename = f"problem_desc_classification_results_{timestamp}.csv"
                output_path = os.path.join(os.getcwd(), output_filename)
                    
                # Prepare dataframe
                print(f"Preparing dataframe with {len(df)} records...")
                df = self.prepare_dataframe(df)
                    
                # Load checkpoint - get processed case numbers
                # processed_case_numbers = []
                # if os.path.exists(checkpoint_file):
                #     with open(checkpoint_file, 'r') as f:
                #         processed_case_numbers = [line.strip() for line in f if line.strip()]
                #     print(f"Loaded checkpoint with {len(processed_case_numbers)} processed case numbers")
                
                # Convert processed case numbers to a set for faster lookups
                # processed_set = set(processed_case_numbers)
                
                # # Find records to process
                # records_to_process = []
                # for idx, row in df.iterrows():
                #     case_number = str(row.get('CaseNumber', f"idx_{idx}"))
                #     if case_number not in processed_set:
                #         records_to_process.append((idx, case_number))
                
                # print(f"Processing {len(records_to_process)} out of {len(df)} total records")
            
                if 'CaseNumber' not in df.columns:
                    df['CaseNumber'] = [f"auto_case_{i}" for i in range(len(df))]
                # Convert dataframe to list of dictionaries for remaining records
                  # df_dict = df.to_dict('records')
                records = df.to_dict('records')
                 # records = [df_dict[idx] for idx, _ in records_to_process]
            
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
                
                # Get case numbers from current batch results
                # for result in results:
                #     case_number = str(result.get('CaseNumber', ''))
                #     if case_number and case_number not in processed_set:
                #         newly_processed_cases.append(case_number)
                
                # Accumulate tokens
                    for key in total_tokens:
                        total_tokens[key] += batch_tokens[key]
                
                # Save checkpoint after each batch
                # if newly_processed_cases:
                #     all_processed = processed_case_numbers + newly_processed_cases
                #     with open(checkpoint_file, 'w') as f:
                #         for case_number in all_processed:
                #             f.write(f"{case_number}\n")
                #     processed_case_numbers = all_processed
                #     processed_set = set(processed_case_numbers)
                #     newly_processed_cases = []
            
            # Calculate processing statistics
                total_time = time.time() - start_time
                minutes = int(total_time // 60)
                seconds = int(total_time % 60)
                
                total_processed = len(all_results)
                compliant = sum(1 for doc in all_results if doc.get("Problem_Desc_Compliance_Classification") == "Compliant")
                non_compliant = total_processed - compliant
                
                for col in df.columns:
                    if col.startswith("processed_") or col.startswith("Cleaned_"):
                        df.drop(col, axis=1, inplace=True)

                # Update the DataFrame with results
                # final_results = []
                for result in all_results:
                    case_number = result.get('CaseNumber')
                    if case_number:
                        idx = df[df['CaseNumber'] == case_number].index
                        if len(idx) > 0:
                            df.loc[idx[0], 'Problem_Desc_Compliance_Classification'] = result.get('Problem_Desc_Compliance_Classification')
                            df.loc[idx[0], 'Problem_Desc_Classification_Explanation'] = result.get('Problem_Desc_Classification_Explanation')
                            # df.loc[idx[0], 'Classification_Probability_v8_2_'] = result.get('Classification_Probability_v8_2_')
                            # df.loc[idx[0], 'Classification_Problem_v8_2_'] = result.get('Classification_Problem_v8_2_')
                
                # Generate summary
                # df.to_csv(output_path, index=False)
                final_results = df.to_dict('records')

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
                    "message": str(final_results),
                    "summary": summary,
                    "metainfo": total_tokens,
                }
            
            else:
                print("No data provided for processing.")
                return {
                    "success": False,
                    "message": "No data provided for processing.",
                    "metainfo": {"total_tokens": 0}
                }
        except Exception as e:
            print(f"Error executing problem description quality check: {str(e)}")
            return {
                "success": False,
                "message": f"Error: {str(e)}",
                "metainfo": {"total_tokens": 0}
            }