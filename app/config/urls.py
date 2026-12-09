"""Root URLs: only `include` (AGENTS.md section 6)."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('research/', include('research.urls')),
    path('recalls/', include('recalls.urls')),
    path('accounts/', include('accounts.urls')),
    path('', include('scanner.urls')),  # /, /scan/, /lookup/, /catalog/
]
