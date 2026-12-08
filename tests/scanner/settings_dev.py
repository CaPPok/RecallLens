"""Settings tối thiểu CHỈ để chạy test và xem trước app scanner khi chưa có skeleton của TV3.

Không dùng cho triển khai. Chạy thử:
    django-admin runserver --settings=tests.scanner.settings_dev --pythonpath=. --pythonpath=app
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "app"
for p in (ROOT, APP_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

SECRET_KEY = "dev-only-insecure-key-do-not-deploy"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "testserver"]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "scanner",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "tests.scanner.urls_dev"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [APP_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]

# SQLite tạm ngoài repo (scanner không có model; chỉ để Django khởi động đầy đủ).
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": Path(tempfile.gettempdir()) / "recalllens_scanner_dev.sqlite3"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
# Session chỉ chứa danh sách id phiên kiểm tra; cookie ký số để không cần bảng DB khi xem trước.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

STATIC_URL = "static/"
STATICFILES_DIRS = [APP_DIR / "static"]

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
