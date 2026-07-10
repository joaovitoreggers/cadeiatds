"""Configurações do projeto Cadeia da Festa Junina — 3º TDS.

Em produção, todas as variáveis sensíveis vêm do ambiente (Easypanel injeta
as env vars do serviço). Em dev local, cai para Defaults convenientes.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


# --- Segurança ---
# Em produção, defina SECRET_KEY via env. O Default vale só para dev.
SECRET_KEY = os.environ.get("SECRET_KEY", "django-insecure-troque-em-producao-cadeia-tds-2026")
DEBUG = env_bool("DEBUG", default=False)
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "*").split(",")

# Easypanel normalmente coloca um proxy na frente; confiar no X-Forwarded-*.
if env_bool("USE_X_FORWARDED", default=True):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", default=False)

# Necessário para o CSRF funcionar atrás do Cloudflare Tunnel/Easypanel: sem
# isso, o Origin (https://seu-dominio) não bate com o Host esperado e o
# Django recusa POSTs (403 CSRF). Por padrão, deriva de ALLOWED_HOSTS; para
# customizar, defina CSRF_TRUSTED_ORIGINS="https://dominio1,https://dominio2".
_csrf_trusted = os.environ.get("CSRF_TRUSTED_ORIGINS", "")
if _csrf_trusted:
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf_trusted.split(",") if o.strip()]
else:
    CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if h and h != "*"]


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "cadeia.apps.CadeiaConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "cadeia_tds.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "cadeia_tds.wsgi.application"
ASGI_APPLICATION = "cadeia_tds.asgi.application"


# --- Banco de dados ---
# Default: PostgreSQL via env. Em dev, defina USE_SQLITE=1 para voltar a SQLite.
if env_bool("USE_SQLITE", default=False):
    DB_PATH = os.environ.get("SQLITE_PATH", str(BASE_DIR / "db.sqlite3"))
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": DB_PATH,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "cadeia"),
            "USER": os.environ.get("DB_USER", "cadeia"),
            "PASSWORD": os.environ.get("DB_PASSWORD", "cadeia"),
            "HOST": os.environ.get("DB_HOST", "postgres"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
# Whitenoise: serve estáticos pelo próprio gunicorn em produção (DEBUG=False).
# CompressedManifestStaticFilesStorage gera hashes nos nomes e gzip, dando
# cache invalidável e leve. Em dev (DEBUG=True) o Django usa o storage padrão.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Autenticação — todas as páginas exigem login (incluindo o painel).
LOGIN_URL = "cadeia:login"
LOGIN_REDIRECT_URL = "cadeia:painel"
LOGOUT_REDIRECT_URL = "cadeia:login"