"""URL gốc tạm cho settings_dev (mô phỏng root urls của TV3)."""

from django.urls import include, path

urlpatterns = [
    path("", include("scanner.urls")),
]
