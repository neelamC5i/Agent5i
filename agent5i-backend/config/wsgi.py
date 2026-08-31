import os
import logging
from django.core.wsgi import get_wsgi_application
from config.settings import TIME_ZONE

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

logger = logging.getLogger(__name__)
