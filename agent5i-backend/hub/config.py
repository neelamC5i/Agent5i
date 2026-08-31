import os

from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.env')
load_dotenv(dotenv_path=env_path)

LLM_METHOD = "azure_chatgpt"

openai_chat_deployment_name = "gpt-5-mini"
openai_chat_model_name = "gpt-5-mini"
openai_embed_deployment_name = "text-embedding-ada-002"

gemini_model_name = "gemini-1.5-pro"

os.environ["OPENAI_API_TYPE"] = "azure"
if LLM_METHOD == "azure_gpt":
    # The API version you want to use: set this to `2022-12-01` for the released version.
    os.environ["OPENAI_API_VERSION"] = "2023-12-01-preview"
elif LLM_METHOD == "azure_chatgpt":
    # The API version you want to use: set this to `2023-05-15` for the released version.
    os.environ["OPENAI_API_VERSION"] = "2024-02-15-preview"

EMAIL_BACKEND = os.getenv('EMAIL_BACKEND')
EMAIL_HOST = os.getenv('EMAIL_HOST')
EMAIL_PORT = os.getenv('EMAIL_PORT')
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS')


AZURE_O1_PREVIEW_CONFIG = {
    "azure_deployment": os.getenv("AZURE_O1_API_DEPLOYMENT"),
    "api_version": os.getenv("AZURE_O1_API_VERSION"),
    "api_key": os.getenv("AZURE_O1_API_KEY"),
    "azure_endpoint": os.getenv("AZURE_O1_API_ENDPOINT"),
    "temperature": 1
}

LLM_CONFIG = {
    "azure_chatgpt": {
        "deployment_name": openai_chat_deployment_name,  # options: gpt-4-prod, gpt-35-turbo-prod, gpt-35-turbo-16k-prod
        "model_name": openai_chat_model_name,  # options: gpt-4, gpt-35-turbo, gpt-35-turbo-16k
        "llm_kwargs": {
            "temperature": 0.0,
            "max_tokens": 4096,
        },
    },
    "gemini": {
        "model_name": gemini_model_name,
        "llm_kwargs": {
            "temperature": 0.1,
            "api_key": os.getenv("GEMINI_API_KEY", "")
        }
    },
    "azure_gpt_o1": {
        "deployment_name": "o1-preview",
        "model_name": "o1-preview",
        "llm_kwargs": {
            **AZURE_O1_PREVIEW_CONFIG
        }
    }
}

openai_vision_deployment_name = "gpt-4o"
openai_vision_model_name = "gpt-4o"

VISION_CONFIG = {
    "azure_chatgpt": {
        "deployment_name": openai_vision_deployment_name,  # options: gpt-4-prod, gpt-35-turbo-prod, gpt-35-turbo-16k-prod
        "model_name": openai_vision_model_name,  # options: gpt-4, gpt-35-turbo, gpt-35-turbo-16k
        "llm_kwargs": {
            "temperature": 0.0,
            "max_tokens": 2000,
            "n": 1
        },
    }
}

AZURE_OPENAI_CONFIG = {
    "gpt4v_endpoint": os.getenv("AZURE_GPT4V_ENDPOINT", "NOT_DEFINED"),
    "gpt4v_key": os.getenv("AZURE_GPT4V_KEY", "NOT_DEFINED"),
    # "gpt4_endpoint": os.getenv("GPT4_ENDPOINT", "NOT_DEFINED"),
    # "gpt4_deployment": os.getenv("GPT4_DEPLOYMENT", "NOT_DEFINED"),
    # "gpt4_key": os.getenv("GPT4_KEY")
}


AZURE_AI_SEARCH_CONFIG = {
    "hr": {
        "service_endpoint": os.getenv("AZURE_AI_ENDPOINT"),
        "service_key": os.getenv("AZURE_AI_KEY"),
        "index_name": os.getenv("AZURE_AI_INDEX_NAME"),
        # "db_name": os.getenv("HR_DB_NAME"),
        # "db_table_name": os.getenv("HR_CHUNKS_COLLECTION_NAME"),
        "embed_service_endpoint": os.getenv("AZURE_EMBED_ENDPOINT"),
        "embed_service_key": os.getenv("AZURE_EMBED_KEY"),
        "embed_model": os.getenv("OPENAI_EMBED_MODEL"),
        "embed_length": 1536,
        # "refresh_from_db": False
    }
}

AZURE_CHUNK_CONFIG = {
    "service_endpoint": os.getenv("AZURE_AI_ENDPOINT"),
    "service_key": os.getenv("AZURE_AI_KEY"),
    "index_name": os.getenv("AZURE_AI_CHUNK_INDEX_NAME"),
    "embed_service_endpoint": os.getenv("AZURE_OPENAI_ENDPOINT"),
    "embed_service_key": os.getenv("AZURE_OPENAI_API_KEY"),
    "embed_model": os.getenv("MODEL_NAME"),
    "embed_length": 1536,

}

HLS_CI_URL_CONFIG = {
    "host": os.getenv("HLS_CI_URL_HOST"),
    "database": os.getenv("HLS_CI_URL_DATABASE"),
    "user": os.getenv("HLS_CI_URL_USER"),
    "password": os.getenv("HLS_CI_URL_PASSWORD")
}


# Use this config to get the endpoint and api key for the model
AZURE_ENDPOINTS = {
    "gpt-4o-hls": {
        "azure_endpoint": os.environ["HLS_AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["HLS_AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o",
        "model_name": "gpt-4o"
    },
    "gpt-4o-hls-2": {
        "azure_endpoint": os.environ["HLS_2_AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["HLS_2_AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o",
        "model_name": "gpt-4o"
    },
    "gpt-4o-hls-3": {
        "azure_endpoint": os.environ["HLS_3_AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["HLS_3_AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o",
        "model_name": "gpt-4o"
    },
    "gpt-4o-hls-4": {
        "azure_endpoint": os.environ["HLS_4_AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["HLS_4_AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o-mini-2",
        "model_name": "gpt-4o-mini"
    },
    "gpt-4o": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o",
        "model_name": "gpt-4o"
    },
    "gpt-4o-mini": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4o-mini",
        "model_name": "gpt-4o-mini"
    },
    "gpt-4": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4",
        "model_name": "gpt-4"
    },
    "gpt-4.1": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4.1",
        "model_name": "gpt-4.1"
    },
    "gpt-4.1-mini": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-4.1-mini",
        "model_name": "gpt-4.1-mini"
    },
    "gpt-5-mini": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-5-mini",
        "model_name": "gpt-5-mini"
    },
    "gpt-5-nano": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-5-nano",
        "model_name": "gpt-5-nano"
    },
    "gpt-5.1-chat": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-5.1-chat",
        "model_name": "gpt-5.1-chat"
    },
    "gpt-5.2-chat": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "gpt-5.2-chat",
        "model_name": "gpt-5.2-chat"
    },
    "model-router": {
        "azure_endpoint": os.environ["AZURE_OPENAI_ENDPOINT"],
        "api_key": os.environ["AZURE_OPENAI_API_KEY"],
        "deployment_name": "model-router",
        "model_name": "model-router"
    },
    "gemini-2.5-pro" : {
        "model_name" : "gemini-2.5-pro",
        "temperature" : 0.1,
        "api_key" : os.environ["GEMINI_API_KEY"]
    },
    "gemini-2.5-flash": {
        "model_name" : "gemini-2.5-flash",
        "temperature" : 0.1,
        "api_key" : os.environ["GEMINI_API_KEY"]
    },
    "gemini-3-pro": {
        "model_name" : "gemini-3-pro",
        "temperature" : 0.1,
        "api_key" : os.environ["GEMINI_API_KEY"]
    },
    "gemini-3-flash": {
        "model_name" : "gemini-3-flash",
        "temperature" : 0.1,
        "api_key" : os.environ["GEMINI_API_KEY"]
    },
    "o1-preview": {
        "azure_endpoint": os.environ["AZURE_O1_API_ENDPOINT"],
        "model_name": "o1-preview",
        "deployment_name": "o1-preview",
        "api_key": os.environ["AZURE_O1_API_KEY"],
    }
}

AZURE_AIFOUNDRY_MODELS = {
    "mistral-small-2503": {
        "model_name": "mistral-small-2503",
        "deployment_name": "mistral-small-2503",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "mistral-medium-2505": {
        "model_name": "mistral-medium-2505",
        "deployment_name": "mistral-medium-2505",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "Mistral-Large-3": {
        "model_name": "Mistral-Large-3",
        "deployment_name": "Mistral-Large-3",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "DeepSeek-R1-0528": {
        "model_name": "DeepSeek-R1-0528",
        "deployment_name": "DeepSeek-R1-0528",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "DeepSeek-V3.2": {
        "model_name": "DeepSeek-V3.2",
        "deployment_name": "DeepSeek-V3.2",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "DeepSeek-V3.2-Speciale": {
        "model_name": "DeepSeek-V3.2-Speciale",
        "deployment_name": "DeepSeek-V3.2-Speciale",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "Llama-4-Maverick-17B-128E-Instruct-FP8": {
        "model_name": "Llama-4-Maverick-17B-128E-Instruct-FP8",
        "deployment_name": "Llama-4-Maverick-17B-128E-Instruct-FP8",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "grok-3": {
        "model_name": "grok-3",
        "deployment_name": "grok-3",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "grok-3-mini": {
        "model_name": "grok-3-mini",
        "deployment_name": "grok-3-mini",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "custom-llm-fnb": {
        "azure_endpoint": os.environ["CUSTOM_LLM_AZURE_OPENAI_ENDPOINT"],
        "model_name": "gpt-4.1-mini-2025-04-14.ft-87951e360dbd4fadb3c32feea05be9d5-v3",
        "deployment_name": "gpt-4.1-mini-2025-04-14.ft-87951e360dbd4fadb3c32feea05be9d5-v3",
        "api_key": os.environ["CUSTOM_LLM_AZURE_OPENAI_API_KEY"],
    },
    "gpt-5.4": {
        "model_name": "gpt-5.4",
        "deployment_name": "gpt-5.4",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),

    },
    "gpt-5.4-mini": {
        "model_name": "gpt-5.4-mini",
        "deployment_name": "gpt-5.4-mini",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),

    },
    "gpt-5.4-nano": {
        "model_name": "gpt-5.4-nano",
        "deployment_name": "gpt-5.4-nano",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
    "gpt-5.4-pro": {
        "model_name": "gpt-5.4-pro",
        "deployment_name": "gpt-5.4-pro",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
        "api_version": "2024-12-01-preview",
    },
    "gpt-5.3-chat": {
        "model_name": "gpt-5.3-chat",
        "deployment_name": "gpt-5.3-chat",
        "api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY") or os.environ.get("AZURE_FOUNDRY_API_KEY"),
        "azure_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT"),
    },
}

BEDROCK_MODELS = {
    "claude-sonnet-4.5": {
        "model_name": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        "region_name": os.environ.get("AWS_REGION", "us-east-1"),
    },
    "claude-haiku-4.5": {
        "model_name": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
        "region_name": os.environ.get("AWS_REGION", "us-east-1"),
    },
    "claude-opus-4.5": {
        "model_name": "us.anthropic.claude-opus-4-5-20251101-v1:0",
        "region_name": os.environ.get("AWS_REGION", "us-east-1"),
    },
    "claude-opus-4.6": {
        "model_name": "us.anthropic.claude-opus-4-6-v1",
        "region_name": os.environ.get("AWS_REGION", "us-east-1"),
    }
}

# ---------------------------------------------------------------------------
# Planner module configuration
# ---------------------------------------------------------------------------

PLANNER_CONFIG = {
    # Azure OpenAI (reuses project-level credentials)
    "azure_openai_endpoint": os.environ.get("AZURE_FOUNDRY_AZURE_ENDPOINT", ""),
    "azure_openai_api_key": os.environ.get("AZURE_AIFOUNDRY_API_KEY", ""),
    "azure_openai_api_version": os.environ.get("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    "azure_openai_chat_deployment": "gpt-5.4-mini",
    # Embeddings use a separately deployed model/resource. Do not send these
    # requests through the chat Foundry endpoint: Azure returns 404 when that
    # resource has no embedding deployment. ``DEPLOYEMENT`` is retained as a
    # fallback for compatibility with the existing environment variable typo.
    "azure_openai_embedding_endpoint": os.environ.get("AZURE_EMBEDDING_ENDPOINT", ""),
    "azure_openai_embedding_api_key": os.environ.get("AZURE_EMBEDDING_API_KEY", ""),
    "azure_openai_embedding_api_version": os.environ.get(
        "AZURE_EMBEDDING_API_VERSION", "2024-02-01"
    ),
    "azure_openai_embedding_model": (
        os.environ.get("AZURE_EMBEDDING_DEPLOYMENT")
        or os.environ.get("AZURE_EMBEDDING_DEPLOYEMENT")
        or "text-embedding-ada-002"
    ),

    # Azure AI Search (reuses project-level credentials)
    "azure_search_endpoint": os.environ.get("PLANNER_AZURE_SEARCH_ENDPOINT", ""),
    # NOTE: the .env var is PLANNER_AZURE_SEARCH_API_KEY (mirrors the OLD
    # AZURE_SEARCH_API_KEY name). Reading the wrong name left the key empty and
    # PlannerSearchClient built zero index clients → zero agents/tools.
    "azure_search_api_key": os.environ.get("PLANNER_AZURE_SEARCH_API_KEY", ""),
    "agent_recommendation_index": os.environ.get("PLANNER_AGENT_RECOMMENDATION_INDEX", "agent-recommendation"),
    "marketing_index": os.environ.get("PLANNER_MARKETING_INDEX", "planner-marketing-agents"),
}

# Domain-to-index mapping
PLANNER_DOMAIN_INDEX_MAP = {
    "Supply Chain": PLANNER_CONFIG["agent_recommendation_index"],
    "Marketing": PLANNER_CONFIG["marketing_index"],
}
