from pathlib import Path
from datetime import timedelta
import asyncio
import os
import sys
from dotenv import load_dotenv

# Windows: ProactorEventLoop's TLS-transport finalizer calls call_soon() on a
# possibly-closed loop (GC'd httpx clients via openai/langchain), raising
# RuntimeError: Event loop is closed. SelectorEventLoop avoids this.
if sys.platform == "win32" and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


env_path = os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..', '.env')
load_dotenv(dotenv_path=env_path)

# Set environment variables to avoid warnings
os.environ["NUMEXPR_MAX_THREADS"] = "4"
os.environ["USER_AGENT"] = "MyDjangoApp/1.0"

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('SECRET_KEY')

DEBUG = os.getenv('DEBUG_MODE', 'False') == 'True'

FRONTEND_HOST = os.getenv('FRONTEND_HOST')
BACKEND_HOST = os.getenv('BACKEND_HOST')

CUSTOM_TOOL_SERVICE_URL = os.getenv(
    'CUSTOM_TOOL_SERVICE_URL', 'https://agenthub-toolbuilder.c5ailabs.com/tool_builder/api/v1')
ALLOWED_HOSTS = ["127.0.0.1", "localhost", FRONTEND_HOST,
                 BACKEND_HOST, "agenthub-prefect.c5ailabs.com", "20.244.25.95", "agent5i.c5ailabs.com", "agent5idev.c5ailabs.com", "agent5i-prefect.c5ailabs.com", "agent5idev-prefect.c5ailabs.com", "20.40.61.21", "135.235.137.202", "4.240.92.100"]

CORS_ALLOWED_ORIGINS = [
    "http://20.244.25.95:8000",
    "http://127.0.0.1:8000",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "https://agent5i.c5ailabs.com",
    "https://agent5idev.c5ailabs.com",
    "https://agent5i-prefect.c5ailabs.com",
    "https://agent5idev-prefect.c5ailabs.com",
    "http://20.40.61.21",
    "http://135.235.137.202",
    "http://4.240.92.100",
    f"https://{FRONTEND_HOST}",
    f"https://{BACKEND_HOST}",
]

CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    "http://20.244.25.95:8000",
    "http://20.40.61.21",
    "http://135.235.137.202",
    "http://4.240.92.100",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "https://agent5i.c5ailabs.com",
    "https://agent5idev.c5ailabs.com",
    "https://agent5i-prefect.c5ailabs.com",
    "https://agent5idev-prefect.c5ailabs.com",
    f"https://{FRONTEND_HOST}",
    f"https://{BACKEND_HOST}",
]

CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
    'content-disposition',
]

INSTALLED_APPS = [
    'hub.main.HubConfig',
    'agents.apps.AgentsConfig',
    'recipes.apps.RecipesConfig',
    'administration.apps.AdministrationConfig',
    'tools.apps.ToolsConfig',
    'user_files.apps.UserFilesConfig',
    'user_workspace.apps.UserWorkspaceConfig',
    'platform_chat.apps.PlatformChatConfig',
    'teams_bot.apps.TeamsBotConfig',
    'knowledge_base.apps.KnowledgeBaseConfig',
    'planner.apps.PlannerConfig',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'django_crontab',
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    'django.middleware.security.SecurityMiddleware',
    'config.middleware.SecurityHeadersMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'opencensus.ext.django.middleware.OpencensusMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR, "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
}

# Security headers — always on
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True

# Production-only security settings (requires HTTPS)
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    CSRF_COOKIE_SECURE = True
    CSRF_COOKIE_HTTPONLY = True

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=48),  # 24-hour access token
    # 7-day refresh token, adjust as needed
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': False,
}

PASSWORD_RESET_TIMEOUT = 14600

LOGGING_MODE = os.getenv('LOGGING_MODE')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'DEBUG',
    },
    'loggers': {
        'urllib3': {
            'level': 'WARNING',
        },
        'httpcore': {
            'level': 'WARNING',
        },
        'httpx': {
            'level': 'WARNING',
        },
    },
}


AZURE_LOGS_KEY = os.getenv('AZURE_LOGS_KEY')
AZURE_LOGS_ENDPOINT = os.getenv('AZURE_LOGS_ENDPOINT')

CURRENT_DB = os.getenv('CURRENT_DB', 'default')
DATABASE_ROUTERS = ['config.db_router.PrimaryDatabaseRouter']

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DEV_DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST'),
        'PORT': os.getenv('DB_PORT'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'options': '-c lock_timeout=30000 -c statement_timeout=120000', 'connect_timeout': 10},
    },
    'production': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('PROD_DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST'),
        'PORT': os.getenv('DB_PORT'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'options': '-c lock_timeout=30000 -c statement_timeout=120000', 'connect_timeout': 10},
    },
    'c5i': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('C5I_DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST'),
        'PORT': os.getenv('DB_PORT'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'options': '-c lock_timeout=30000 -c statement_timeout=120000', 'connect_timeout': 10},
    },
    'genai': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('GENAI_DB_NAME'),
        'USER': os.getenv('GENAI_DB_USER'),
        'PASSWORD': os.getenv('GENAI_DB_PASSWORD'),
        'HOST': os.getenv('GENAI_DB_HOST'),
        'PORT': os.getenv('GENAI_DB_PORT'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'options': '-c lock_timeout=30000 -c statement_timeout=120000', 'connect_timeout': 10},
    },
}


# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
]

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Kolkata'

USE_I18N = True

USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, "static/")

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

ADMIN_EMAIL = 'ailabs.admin@course5i.com'

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = 'smtp.office365.com'
EMAIL_PORT = 587
EMAIL_HOST_USER = ADMIN_EMAIL
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = True

DEVELOPER_IDS = ["sai.t@c5i.ai",
                 "sumant.agnihotri@c5i.ai", "abhishek1.singh@c5i.ai"]

CRONJOBS = [
    ('0 21 * * 0', 'django.core.management.call_command', ['reset_tokens']),
]

# Prefect Related Settings
WORK_POOL_NAME = "parallel-agent-flows"
# WORK_POOL_NAME="debug"

# SERVER_WORK_DIR can be set via environment variable, otherwise defaults to recipes directory in BASE_DIR
SERVER_WORK_DIR = "/app/recipes"
# SERVER_WORK_DIR = "/home/abhisheksingh/Projects/work/agent5i-backend/recipes"

AZURE_STORAGE_ACCOUNT_NAME = os.getenv('AZURE_BLOB_ACCOUNT_NAME')
AZURE_STORAGE_ACCOUNT_KEY = os.getenv('AZURE_BLOB_ACCOUNT_KEY')
AZURE_STORAGE_CONTAINER_NAME = 'static'

# Signed download URLs for user file list (minutes)
USER_FILES_SIGNED_URL_EXPIRATION_MINUTES = int(
    os.getenv('USER_FILES_SIGNED_URL_EXPIRATION_MINUTES', '60')
)

# Microsoft Teams bot (Bot Framework)
TEAMS_BOT_ENABLED = os.getenv('TEAMS_BOT_ENABLED', 'False') == 'True'
MICROSOFT_APP_ID = os.getenv('MICROSOFT_APP_ID', '')
MICROSOFT_APP_PASSWORD = os.getenv('MICROSOFT_APP_PASSWORD', '')
# Required for single-tenant bots (default for new Azure Bot registrations).
# Find in Azure Portal → App registrations → your bot → Directory (tenant) ID.
MICROSOFT_APP_TENANT_ID = os.getenv('MICROSOFT_APP_TENANT_ID', '')
# DEBUG-only: skip Bot Framework JWT validation for local testing
TEAMS_BOT_SKIP_AUTH = os.getenv('TEAMS_BOT_SKIP_AUTH', 'False') == 'True'
# Web Chat testing: email to use when testing via Azure Portal's "Test in Web Chat"
TEAMS_WEBCHAT_TEST_EMAIL = os.getenv('TEAMS_WEBCHAT_TEST_EMAIL', 'abhishek1.singh@c5i.ai')

#Knowledge base index
KNOWLEDGE_BASE_SEARCH_INDEX = os.getenv('KNOWLEDGE_BASE_SEARCH_INDEX', 'agent5i-kb')

#MSFT Oauth
OUTLOOK_CLIENT_ID = os.getenv('OUTLOOK_CLIENT_ID', None)
OUTLOOK_CLIENT_SECRET = os.getenv('OUTLOOK_CLIENT_SECRET', None)
OUTLOOK_TENANT_ID = os.getenv('OUTLOOK_TENANT_ID', None)
OUTLOOK_REDIRECT_URI = os.getenv('OUTLOOK_REDIRECT_URI', None)
