"""
Module Name: base.py
Description: This module initializes and returns an instance of a large language model (LLM).
Supports Azure OpenAI, Gemini, Azure AI Foundry models, and O1 models.
"""

import os
import asyncio
from dotenv import load_dotenv
from hub.utils.logging_handler import logging

from langchain_openai import AzureChatOpenAI
from langchain_aws import ChatBedrockConverse
from langchain_google_genai import ChatGoogleGenerativeAI

from azure.identity import DefaultAzureCredential
from administration.models import Credentials
from administration.utils import check_model_access

from hub.config import AZURE_ENDPOINTS, AZURE_AIFOUNDRY_MODELS, BEDROCK_MODELS

def get_token():
    """Get Azure AD token using DefaultAzureCredential."""
    return DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token


env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.env')
load_dotenv(dotenv_path=env_path)


def _get_api_version_for_model(model_name):
    """
    Determine the appropriate API version for a given model.
    
    Args:
        model_name (str): The model name to check
        
    Returns:
        str: API version string
    """
    if not model_name:
        return "2023-12-01-preview"
    
    model_name_lower = model_name.lower()
    if "o1" in model_name_lower:
        return "2024-12-01-preview"
    return "2023-12-01-preview"


def _is_model_without_temperature(model_name, deployment_name, original_model_name):
    """
    Check if a model doesn't support temperature parameter.
    
    Args:
        model_name (str): Model name from config
        deployment_name (str): Deployment name from config
        original_model_name (str): Original model name from kwargs
        
    Returns:
        bool: True if model doesn't support temperature
    """
    model_name_lower = (model_name or "").lower()
    deployment_name_lower = (deployment_name or "").lower()
    original_model_name_lower = (original_model_name or "").lower()
    
    return (
        "gpt-5.1" in model_name_lower or "gpt-5.1" in deployment_name_lower or "gpt-5.1" in original_model_name_lower or
        "gpt-5.2" in model_name_lower or "gpt-5.2" in deployment_name_lower or "gpt-5.2" in original_model_name_lower or
        "gpt-5.3-chat" in model_name_lower or "gpt-5.3-chat" in deployment_name_lower or "gpt-5.3-chat" in original_model_name_lower or
        "o1" in model_name_lower or "o1" in deployment_name_lower or "o1" in original_model_name_lower
    )


def _detect_llm_method_from_name(model_name):
    """
    Detect LLM method type from model name.
    
    Args:
        model_name (str): The model name
        
    Returns:
        str: Detected LLM method ('gemini', 'azure_gpt_o1', or 'azure_chatgpt')
    """
    if not model_name:
        return "azure_chatgpt"
    
    model_name_lower = model_name.lower()
    if "gemini" in model_name_lower:
        return "gemini"
    elif "o1" in model_name_lower:
        return "azure_gpt_o1"
    elif "claude" in model_name_lower:
        return "bedrock"
    return "azure_chatgpt"


def _get_api_key_from_environment(model_name):
    """
    Get API key from environment variables based on model name.
    
    Args:
        model_name (str): The model name
        
    Returns:
        str: API key or None
    """
    if not model_name:
        return os.getenv("AZURE_OPENAI_API_KEY")
    
    model_name_lower = model_name.lower()
    if "hls" in model_name_lower:
        if "hls-2" in model_name_lower:
            return os.getenv("HLS_2_AZURE_OPENAI_API_KEY")
        elif "hls-3" in model_name_lower:
            return os.getenv("HLS_3_AZURE_OPENAI_API_KEY")
        elif "hls-4" in model_name_lower:
            return os.getenv("HLS_4_AZURE_OPENAI_API_KEY")
        else:
            return os.getenv("HLS_AZURE_OPENAI_API_KEY")
    elif "o1" in model_name_lower:
        return os.getenv("AZURE_O1_API_KEY")
    return os.getenv("AZURE_OPENAI_API_KEY")


def _get_credentials_sync_or_async(llm_name):
    """
    Fetch credentials from database, handling both sync and async contexts.
    
    Args:
        llm_name (str): The model name to look up
        
    Returns:
        Credentials object or None
    """
    try:
        # Check if we're in an async context by trying to get the running loop
        loop = asyncio.get_running_loop()
        # We're in an async context - run the DB query in a thread pool
        # to avoid blocking the event loop
        import concurrent.futures
        def _sync_db_query():
            return Credentials.objects.filter(name=llm_name).first()
        
        # Run the sync DB query in a thread pool executor
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(_sync_db_query)
            return future.result()
    except RuntimeError:
        # No event loop running, we're in sync context - query directly
        return Credentials.objects.filter(name=llm_name).first()


def extract_config(llm_model=None, llm_method='azure_chatgpt', kwargs={}):
    """
    Extract configuration details for the LLM.

    Args:
        llm_model: The LLM model object from the database (if available).
        llm_method (str): The method to initialize the LLM (deprecated, auto-detected from model_name).
        kwargs (dict): Additional parameters for the LLM configuration.

    Returns:
        dict: A dictionary containing the configuration details.
    """
    if llm_model:
        # Handle database model
        model_name_for_check = (llm_model.model_name or llm_model.name or "").lower()
        api_version = llm_model.api_version
        
        # Ensure o1 models use correct API version
        if "o1" in model_name_for_check:
            api_version = "2024-12-01-preview"
            os.environ["OPENAI_API_VERSION"] = api_version
        else:
            # Check if environment variable is set (e.g., for structured output requiring newer API version)
            # Use environment variable if it's set, as it may be explicitly set for a specific purpose
            env_api_version = os.getenv("OPENAI_API_VERSION")
            if env_api_version:
                api_version = env_api_version
        
        return {
            "API_VERSION": api_version,
            "END_POINT": llm_model.base_url,
            "DEPLOYMENT_NAME": llm_model.name,
            "MODEL_NAME": llm_model.model_name,
            "API_KEY": llm_model.api_key if hasattr(llm_model, 'api_key') else None,
            "CONFIG_DATA": kwargs.get("llm_kwargs", {}),
        }
    
    # Handle config-based models
    model_name = kwargs.get("model_name", "")
    
    # Check if model is in AZURE_AIFOUNDRY_MODELS
    if model_name and model_name in AZURE_AIFOUNDRY_MODELS:
        aifoundry_config = AZURE_AIFOUNDRY_MODELS.get(model_name)
        return {
            "IS_AIFOUNDRY": True,
            "END_POINT": aifoundry_config.get("azure_endpoint"),
            "DEPLOYMENT_NAME": aifoundry_config.get("deployment_name"),
            "MODEL_NAME": aifoundry_config.get("model_name"),
            "API_KEY": aifoundry_config.get("api_key"),
            "CONFIG_DATA": kwargs.get("llm_kwargs", {}),
        }
    
    # Get endpoint config from AZURE_ENDPOINTS
    endpoint_config = AZURE_ENDPOINTS.get(model_name) if model_name else AZURE_ENDPOINTS.get("gpt-5-mini")
    
    # Handle custom Gemini models not in AZURE_ENDPOINTS
    if endpoint_config is None and "gemini" in (model_name or "").lower():
        return {
            "IS_AIFOUNDRY": False,
            "IS_GEMINI": True,
            "MODEL_NAME": model_name,
            "API_KEY": kwargs.get("llm_kwargs", {}).get("api_key") or os.getenv("GEMINI_API_KEY"),
            "CONFIG_DATA": kwargs.get("llm_kwargs", {}),
        }
    elif model_name and model_name in BEDROCK_MODELS:
        bedrock_config = BEDROCK_MODELS.get(model_name)
        return {
            "IS_BEDROCK": True,
            "MODEL_NAME": bedrock_config.get("model_name"),
            "REGION_NAME": bedrock_config.get("region_name"),
            "CONFIG_DATA": kwargs.get("llm_kwargs", {}),
        }
    
    # Default fallback
    if endpoint_config is None:
        endpoint_config = AZURE_ENDPOINTS.get("gpt-5-mini")

    # Determine API version
    if "OPENAI_API_VERSION" in os.environ:
        api_version = os.environ["OPENAI_API_VERSION"]
    else:
        api_version = _get_api_version_for_model(model_name)
        os.environ["OPENAI_API_VERSION"] = api_version
    
    return {
        "IS_AIFOUNDRY": False,
        "API_VERSION": api_version,
        "END_POINT": endpoint_config.get("azure_endpoint") if endpoint_config else None,
        "DEPLOYMENT_NAME": endpoint_config.get("deployment_name") if endpoint_config else None,
        "MODEL_NAME": endpoint_config.get("model_name") if endpoint_config else model_name,
        "API_KEY": endpoint_config.get("api_key") if endpoint_config else None,
        "CONFIG_DATA": kwargs.get("llm_kwargs", {}),
    }


def _initialize_gemini_llm(config, llm_model, kwargs):
    """
    Initialize Gemini LLM instance.
    
    Args:
        config (dict): Configuration dictionary
        llm_model: Database model object (if available)
        kwargs (dict): Additional parameters
        
    Returns:
        ChatGoogleGenerativeAI: Initialized Gemini LLM instance
    """
    # Determine model name
    if llm_model and llm_model.model_name:
        gemini_model = llm_model.model_name
    else:
        gemini_model = config.get("MODEL_NAME") or kwargs.get("model_name", "gemini-1.5-pro")
    
    # Prepare config with API key
    gemini_config = dict(config["CONFIG_DATA"])
    if not gemini_config.get("api_key"):
        gemini_config["api_key"] = config.get("API_KEY") or os.getenv("GEMINI_API_KEY")
    
    llm = ChatGoogleGenerativeAI(model=gemini_model, **gemini_config)
    logging.info(f"Gemini Model Loaded: {gemini_model}")
    return llm

def _initialize_bedrock_llm(config):
    """
    Initialize Bedrock LLM instance.
    
    Args:
        config (dict): Configuration dictionary
    """
    bedrock_model = config.get("MODEL_NAME")
    bedrock_config = dict(config["CONFIG_DATA"])
    
    # Add region_name if specified
    if config.get("REGION_NAME"):
        bedrock_config["region_name"] = config["REGION_NAME"]
    
    # Add AWS credentials from environment if not already in config
    if "aws_access_key_id" not in bedrock_config:
        aws_access_key = os.environ.get("AWS_ACCESS_KEY")
        if aws_access_key:
            bedrock_config["aws_access_key_id"] = aws_access_key
    
    if "aws_secret_access_key" not in bedrock_config:
        aws_secret_key = os.environ.get("AWS_SECRET_KEY")
        if aws_secret_key:
            bedrock_config["aws_secret_access_key"] = aws_secret_key

    # Bedrock ConverseStream is selected by the client on astream — do not pass
    # OpenAI-style ``streaming`` into the Converse request body.
    bedrock_config.pop("streaming", None)

    llm = ChatBedrockConverse(model=bedrock_model, **bedrock_config)
    logging.info(f"Bedrock Model Loaded: {bedrock_model}")
    return llm

def _initialize_azure_chat_openai(config, api_version, use_credential=False):
    """
    Initialize AzureChatOpenAI instance.
    
    Args:
        config (dict): Configuration dictionary
        api_version (str): API version to use
        use_credential (bool): Whether to use DefaultAzureCredential instead of API key
        
    Returns:
        AzureChatOpenAI: Initialized AzureChatOpenAI instance
    """
    llm_kwargs = dict(config["CONFIG_DATA"])
    
    common_params = {
        "azure_endpoint": config.get("END_POINT"),
        "deployment_name": config.get("DEPLOYMENT_NAME"),
        "model_name": config.get("MODEL_NAME"),
        "api_version": api_version,
        **llm_kwargs
    }
    
    if use_credential or not config.get("API_KEY"):
        llm = AzureChatOpenAI(
            azure_ad_token_provider=get_token,
            **common_params
        )
        logging.info(f"AzureChatOpenAI loaded with DefaultAzureCredential! API Version: {api_version}")
    else:
        llm = AzureChatOpenAI(
            api_key=config.get("API_KEY"),
            **common_params
        )
        logging.info(f"AzureChatOpenAI loaded with API key! API Version: {api_version}")
    
    return llm


def get_llm_instance(user=None, llm_method='azure_chatgpt', **kwargs):
    """
    Initialize and return an LLM instance.
    
    Automatically detects the LLM type from model_name:
    - Models with "gemini" in name -> ChatGoogleGenerativeAI
    - Models with "o1" in name -> AzureChatOpenAI with O1 settings
    - Models in AZURE_AIFOUNDRY_MODELS -> AzureChatOpenAI with API version 2024-05-01-preview
    - Otherwise -> AzureChatOpenAI

    Args:
        user: User object for database credential lookup
        llm_method (str): Deprecated - LLM type is auto-detected from model_name
        **kwargs: Additional parameters including:
            - model_name (str): Name of the model to use
            - llm_kwargs (dict): Additional LLM configuration parameters

    Returns:
        LLM instance or None if initialization fails
    """
    llm = None

    try:
        # Get model name from kwargs
        llm_name = kwargs.get("model_name", "gpt-5-mini")

        # Enforce model access restrictions if a user is provided
        if user is not None and llm_name:
            if not check_model_access(user, llm_name):
                logging.warning(f"User {getattr(user, 'id', None)} is not allowed to access model '{llm_name}'.")
                return None
        
        # Detect LLM method from model name
        detected_llm_method = _detect_llm_method_from_name(llm_name)
        effective_llm_method = detected_llm_method if llm_name else llm_method

        print(f"Effective LLM Method: {effective_llm_method}")
        
        # Fetch model from database if available (all users can access all models)
        # Use helper function that handles both sync and async contexts
        llm_model = None
        if llm_name:
            llm_model = _get_credentials_sync_or_async(llm_name)
            if llm_model:
                logging.debug(f"Model fetched from DB: {llm_name}")
                # Update method based on DB model name
                if llm_model.model_name:
                    effective_llm_method = _detect_llm_method_from_name(llm_model.model_name)
        
        # Extract configuration
        config = extract_config(llm_model, effective_llm_method, kwargs)

        # Handle Gemini models early (return immediately)
        if effective_llm_method == "gemini":
            return _initialize_gemini_llm(config, llm_model, kwargs)
        elif effective_llm_method == "bedrock":
            return _initialize_bedrock_llm(config)

        # Get API key from environment if not in config (for Azure models only)
        if not config.get("API_KEY") and effective_llm_method != "gemini":
            config["API_KEY"] = _get_api_key_from_environment(kwargs.get("model_name", "gpt-5-mini"))
        
        # Check if model is in AZURE_AIFOUNDRY_MODELS
        model_name_to_check = None
        if llm_model:
            model_name_to_check = llm_name if llm_name in AZURE_AIFOUNDRY_MODELS else (
                llm_model.model_name if llm_model.model_name in AZURE_AIFOUNDRY_MODELS else None
            )
        else:
            model_name_to_check = kwargs.get("model_name", "")
            if model_name_to_check not in AZURE_AIFOUNDRY_MODELS:
                model_name_to_check = config.get("MODEL_NAME", "")
        
        # Handle AI Foundry models - use AzureChatOpenAI instead of AzureAIChatCompletionsModel
        if model_name_to_check and model_name_to_check in AZURE_AIFOUNDRY_MODELS:
            aifoundry_config = AZURE_AIFOUNDRY_MODELS.get(model_name_to_check)
            # Use AzureChatOpenAI with API version 2024-05-01-preview for AI Foundry models
            api_version = "2024-05-01-preview"
            llm_kwargs = dict(config.get("CONFIG_DATA", {}))
            
            # Filter out unsupported parameters only for Mistral models
            # Mistral models don't support max_tokens, max_completion_tokens, or n parameter
            # Other AI Foundry models (grok, DeepSeek, Llama) do support these parameters
            model_name_lower = model_name_to_check.lower()
            if "mistral" in model_name_lower:
                unsupported_params = ["max_tokens", "max_completion_tokens", "n"]
                for param in unsupported_params:
                    if param in llm_kwargs:
                        del llm_kwargs[param]
                        logging.debug(f"Removed unsupported parameter '{param}' for Mistral model: {model_name_to_check}")
            
            # Foundry path returns before the shared temperature strip below; some models only allow default temperature
            if _is_model_without_temperature(
                aifoundry_config.get("model_name"),
                aifoundry_config.get("deployment_name"),
                kwargs.get("model_name", "") or model_name_to_check,
            ) and "temperature" in llm_kwargs:
                del llm_kwargs["temperature"]
                logging.debug(
                    f"Removed temperature for AI Foundry model (API default only): {model_name_to_check}"
                )
            
            llm = AzureChatOpenAI(
                azure_endpoint=aifoundry_config.get("azure_endpoint"),
                api_key=aifoundry_config.get("api_key"),
                model=aifoundry_config.get("model_name"),  # or deployment_name - Azure named the deployment
                api_version=api_version,
                **llm_kwargs
            )
            logging.info(f"Azure AI Foundry Model loaded with AzureChatOpenAI: {aifoundry_config.get('model_name')}, API Version: {api_version}")
            return llm
        
        # Log configuration (skip for AI Foundry models)
        if not config.get("IS_AIFOUNDRY", False):
            logging.debug(
                f"LLM Config - Model: {config.get('MODEL_NAME', 'N/A')}, "
                f"Endpoint: {config.get('END_POINT', 'N/A')}, "
                f"API Version: {config.get('API_VERSION', 'N/A')}"
            )

        # Remove temperature for models that don't support it
        if effective_llm_method != "gemini":
            is_model_without_temp = _is_model_without_temperature(
                config.get("MODEL_NAME"),
                config.get("DEPLOYMENT_NAME"),
                kwargs.get("model_name", "")
            )
            if is_model_without_temp and "temperature" in config["CONFIG_DATA"]:
                config["CONFIG_DATA"].pop("temperature")
                logging.debug(
                    f"Removed temperature parameter for model: {config.get('MODEL_NAME')} "
                    f"(deployment: {config.get('DEPLOYMENT_NAME')})"
                )

        # Determine API version
        api_version = config.get("API_VERSION") or os.getenv("OPENAI_API_VERSION") or "2023-12-01-preview"
        
        # Ensure o1 models use correct API version
        model_name_check = (config.get("MODEL_NAME") or config.get("DEPLOYMENT_NAME") or kwargs.get("model_name", "")).lower()
        if "o1" in model_name_check:
            api_version = "2024-12-01-preview"
            os.environ["OPENAI_API_VERSION"] = api_version

        # Initialize AzureChatOpenAI (works for both azure_chatgpt and azure_gpt_o1)
        if effective_llm_method in ['azure_chatgpt', 'azure_gpt_o1']:
            use_credential = not config.get("API_KEY")
            if use_credential and effective_llm_method == "azure_gpt_o1":
                logging.warning("No API key found for GPT-O1! Attempting to use DefaultAzureCredential (may fail locally)")
            elif use_credential:
                logging.warning("No API key found! Attempting to use DefaultAzureCredential (may fail locally)")
            
            llm = _initialize_azure_chat_openai(config, api_version, use_credential=use_credential)
        
        elif effective_llm_method == 'huggingface':
            logging.warning("Huggingface method not implemented.")
        
        else:
            logging.warning(f"Unknown LLM method: {effective_llm_method}")

    except Exception as e:
        logging.error(f"Error initializing LLM: {e}", exc_info=True)

    return llm