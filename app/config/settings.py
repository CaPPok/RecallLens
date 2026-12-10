"""Django settings for RecallLens (T3.02).

All configuration comes from environment variables (see `.env.example`).
A `.env` file at the repository root is loaded if present; real environment
variables take precedence.
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # app/
REPO_ROOT = BASE_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))  # allow `import src...`

load_dotenv(REPO_ROOT / '.env', override=False)


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, '').strip()
    return int(raw) if raw else default


def env_path(name: str, default: str) -> Path:
    path = Path(os.environ.get(name, '').strip() or default)
    return path if path.is_absolute() else REPO_ROOT / path


DEBUG = env_bool('DJANGO_DEBUG', False)
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '').strip()
if not SECRET_KEY or SECRET_KEY == 'change-me-generate-your-own':
    if DEBUG or 'pytest' in sys.modules:
        SECRET_KEY = 'insecure-local-development-key-recalllens'
    else:
        raise ImproperlyConfigured(
            'Đặt DJANGO_SECRET_KEY trong .env (xem .env.example), hoặc DJANGO_DEBUG=True khi chạy thử.')
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'recalls',
    'scanner',
    'research',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {'default': {
    'ENGINE': 'django.db.backends.sqlite3',
    'NAME': env_path('DJANGO_DB_PATH', 'db.sqlite3'),
}}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.' + name}
    for name in ('UserAttributeSimilarityValidator', 'MinimumLengthValidator',
                 'CommonPasswordValidator', 'NumericPasswordValidator')
]

LANGUAGE_CODE = 'vi'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = REPO_ROOT / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Privacy: never log uploaded images or user data (AGENTS.md rule 10).
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
}

# --- RecallLens (see .env.example) ---
RECALLLENS_ENGINE = os.environ.get('RECALLLENS_ENGINE', 'real').strip().lower()
RECALLLENS_DATASET = os.environ.get('RECALLLENS_DATASET', 'csv').strip().lower()
if RECALLLENS_ENGINE not in ('real', 'mock'):
    raise ImproperlyConfigured('RECALLLENS_ENGINE phải là real hoặc mock.')
if RECALLLENS_DATASET not in ('csv', 'db'):
    raise ImproperlyConfigured('RECALLLENS_DATASET phải là csv hoặc db.')
RECALLLENS_DATA_DIR = env_path('RECALLLENS_DATA_DIR', 'data/processed')
RECALLLENS_ARTIFACTS_DIR = env_path('RECALLLENS_ARTIFACTS_DIR', 'artifacts')
RECALLLENS_TMP_DIR = env_path('RECALLLENS_TMP_DIR', 'tmp/uploads')
RECALLLENS_BACKUP_DIR = env_path('RECALLLENS_BACKUP_DIR', 'backups')
RECALLLENS_UPLOAD_TTL_MIN = env_int('RECALLLENS_UPLOAD_TTL_MIN', 15)
# Chạy OCR một lần trên ảnh mẫu khi runserver khởi động (engine thật), để lượt quét đầu không chờ khởi tạo.
RECALLLENS_OCR_WARMUP = env_bool('RECALLLENS_OCR_WARMUP', True)
RECALLLENS_MAX_IMAGES = env_int('RECALLLENS_MAX_IMAGES', 4)
RECALLLENS_MAX_IMAGE_MB = env_int('RECALLLENS_MAX_IMAGE_MB', 10)
