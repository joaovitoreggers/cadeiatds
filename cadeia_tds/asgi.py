"""ASGI config for cadeia_tds.

PODERIA EVOLUIR: para painel em tempo real instantâneo (sem polling),
substituir o polling JS por WebSockets via Django Channels. Mantendo esta
config ASGI, a migração futura é direta — basta envolver get_asgi_application
com ProtocolTypeRouter / URLRouter de Channels.
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cadeia_tds.settings")
application = get_asgi_application()