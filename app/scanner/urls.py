from django.urls import path, re_path

from . import views

app_name = "scanner"

SCAN_ID = r"(?P<scan_id>[0-9a-f]{32})"

urlpatterns = [
    path("", views.home, name="home"),
    path("kiem-tra/", views.upload, name="upload"),
    re_path(rf"^kiem-tra/{SCAN_ID}/xac-minh/$", views.verify, name="verify"),
    re_path(rf"^kiem-tra/{SCAN_ID}/ket-qua/$", views.result, name="result"),
    re_path(rf"^kiem-tra/{SCAN_ID}/them-anh/$", views.add_images, name="add_images"),
    re_path(rf"^kiem-tra/{SCAN_ID}/anh/(?P<index>[0-3])\.jpg$", views.preview_image, name="preview"),
    path("tra-cuu/", views.manual, name="manual"),
    path("danh-muc/", views.recall_list, name="recall_list"),
    re_path(r"^danh-muc/(?P<record_id>[A-Za-z0-9_-]{1,40})/$", views.recall_detail, name="recall_detail"),
]
