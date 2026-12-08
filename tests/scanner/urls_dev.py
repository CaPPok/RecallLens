"""URL gốc tạm cho settings_dev (mô phỏng root urls của TV3)."""

from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="scanner:upload"), name="home"),
    path("", include("scanner.urls")),
]
