"""Django settings. Secrets and environment-specific values come from env or .env."""
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env(path):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env(BASE_DIR / ".env")
load_env(BASE_DIR / ".env.local")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


ON_VERCEL = env_bool("VERCEL", False)
DEBUG = env_bool("DEBUG", False)
if ON_VERCEL and DEBUG:
    raise ImproperlyConfigured("DEBUG must be disabled on Vercel deployments.")
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 40:
    raise ImproperlyConfigured("Set a long random SECRET_KEY in the deployment environment or .env.")

VERCEL_HOSTS = [
    os.environ[name].strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    for name in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL")
    if os.environ.get(name)
]
ALLOWED_HOSTS = list(dict.fromkeys(env_list("ALLOWED_HOSTS", "127.0.0.1,localhost") + VERCEL_HOSTS))
if any("*" in host or host.startswith(".") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Wildcard ALLOWED_HOSTS entries are not permitted; use explicit hostnames.")
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(
    env_list("CSRF_TRUSTED_ORIGINS") + [f"https://{host}" for host in VERCEL_HOSTS]
))
SITE_URL = os.environ.get(
    "SITE_URL",
    "https://" + (os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL", ""))
    if ON_VERCEL else "http://127.0.0.1:8000",
).rstrip("/")
# Keep False on test/staging copies so search engines don't index them.
ALLOW_INDEXING = env_bool("ALLOW_INDEXING", False)
ADMIN_PATH = os.environ.get("ADMIN_URL", "manage-desk/").strip("/")
if not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", ADMIN_PATH):
    raise ImproperlyConfigured("ADMIN_URL must be a non-empty path using letters, numbers, '_' or '-'.")
ADMIN_URL = ADMIN_PATH + "/"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "axes",
    "website",
    "bookings",
    "portal",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "config.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",  # must stay last
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

# PostgreSQL remains the production database. SQLite is an opt-in local prototype only.
LOCAL_SQLITE = env_bool("LOCAL_SQLITE", False)
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if LOCAL_SQLITE:
    if ON_VERCEL:
        raise ImproperlyConfigured("LOCAL_SQLITE is for local development and cannot be enabled on Vercel.")
    sqlite_path = Path(os.environ.get("SQLITE_PATH", BASE_DIR / "db.sqlite3")).expanduser()
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": sqlite_path}}
else:
    if not DATABASE_URL:
        raise ImproperlyConfigured("DATABASE_URL is required; configure the Supabase PostgreSQL connection string.")
    if urlparse(DATABASE_URL).scheme not in {"postgres", "postgresql", "postgresql+psycopg"}:
        raise ImproperlyConfigured("DATABASE_URL must use PostgreSQL; set LOCAL_SQLITE=1 only for local prototyping.")
    DATABASES = {"default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=0,
        conn_health_checks=True,
        ssl_require=True,
    )}
    DATABASES["default"].setdefault("OPTIONS", {}).update({
        "connect_timeout": 10,
        # Keep compatibility with Supabase's transaction pooler and serverless connections.
        "prepare_threshold": None,
    })
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Shared across Vercel function instances via Postgres; local SQLite prototypes use process memory.
CACHES = ({"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "martin-local"}}
          if LOCAL_SQLITE else
          {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "django_cache"}})

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # hours
AXES_RESET_ON_SUCCESS = True
AXES_VERBOSE = False
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Kigali"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": (
        "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
        else "whitenoise.storage.CompressedManifestStaticFilesStorage")},
}

# Optional persistent uploads through Supabase Storage's S3-compatible API.
# Create a public bucket and set all five SUPABASE_STORAGE_* values in Vercel.
STORAGE_BUCKET = os.environ.get("SUPABASE_STORAGE_BUCKET", "").strip()
STORAGE_ACCESS_KEY = os.environ.get("SUPABASE_STORAGE_ACCESS_KEY_ID", "").strip()
STORAGE_SECRET_KEY = os.environ.get("SUPABASE_STORAGE_SECRET_ACCESS_KEY", "").strip()
if any((STORAGE_BUCKET, STORAGE_ACCESS_KEY, STORAGE_SECRET_KEY)):
    if not all((STORAGE_BUCKET, STORAGE_ACCESS_KEY, STORAGE_SECRET_KEY)):
        raise ImproperlyConfigured("Set the bucket, access key, and secret key together for Supabase Storage.")
    STORAGE_ENDPOINT = os.environ.get("SUPABASE_STORAGE_ENDPOINT", "").strip()
    STORAGE_REGION = os.environ.get("SUPABASE_STORAGE_REGION", "").strip()
    if not STORAGE_ENDPOINT or not STORAGE_REGION:
        raise ImproperlyConfigured("Set SUPABASE_STORAGE_ENDPOINT and SUPABASE_STORAGE_REGION from Supabase S3 settings.")
    STORAGE_HOST = urlparse(STORAGE_ENDPOINT).netloc
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": STORAGE_BUCKET,
            "access_key": STORAGE_ACCESS_KEY,
            "secret_key": STORAGE_SECRET_KEY,
            "endpoint_url": STORAGE_ENDPOINT,
            "region_name": STORAGE_REGION,
            "addressing_style": "path",
            "signature_version": "s3v4",
            "querystring_auth": False,
            "custom_domain": f"{STORAGE_HOST}/storage/v1/object/public/{STORAGE_BUCKET}",
            "url_protocol": "https:",
            "default_acl": None,
            "file_overwrite": False,
        },
    }
elif ON_VERCEL:
    raise ImproperlyConfigured(
        "Configure a persistent Supabase Storage bucket for admin image uploads before deploying to Vercel."
    )

DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024  # non-file request data
MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024

# Public form limits: submissions allowed per visitor IP per hour.
FORM_RATE_LIMIT = int(os.environ.get("FORM_RATE_LIMIT", "10"))
# Vercel is a trusted reverse proxy; other hosts remain opt-in.
try:
    TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "1" if ON_VERCEL else "0"))
except ValueError as exc:
    raise ImproperlyConfigured("TRUSTED_PROXY_COUNT must be a non-negative integer.") from exc
if TRUSTED_PROXY_COUNT < 0 or (ON_VERCEL and TRUSTED_PROXY_COUNT == 0):
    raise ImproperlyConfigured("TRUSTED_PROXY_COUNT must be positive on Vercel and non-negative elsewhere.")
AXES_CLIENT_IP_CALLABLE = "config.utils.client_ip"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

HTTPS = ON_VERCEL or env_bool("HTTPS", not DEBUG)
SECURE_SSL_REDIRECT = HTTPS
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
SECURE_HSTS_SECONDS = int(os.environ.get("HSTS_SECONDS", "31536000" if ON_VERCEL else "3600")) if HTTPS else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("HSTS_INCLUDE_SUBDOMAINS")
SECURE_HSTS_PRELOAD = env_bool("HSTS_PRELOAD")
if ON_VERCEL or env_bool("BEHIND_HTTPS_PROXY"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 8
EMAIL_BACKEND = ("django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST
                 else "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "website@localhost")
NOTIFY_EMAILS = env_list("NOTIFY_EMAILS")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
