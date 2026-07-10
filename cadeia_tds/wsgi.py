"""WSGI config for cadeia_tds."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cadeia_tds.settings")
application = get_wsgi_application()