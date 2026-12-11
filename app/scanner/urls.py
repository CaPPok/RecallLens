from django.urls import path, re_path

from . import views

app_name = "scanner"

# Route theo PLAN.md T4.01; <review_id> là mã ngẫu nhiên 32 ký tự hex của một lượt quét.
REVIEW_ID = r"(?P<review_id>[0-9a-f]{32})"

urlpatterns = [
    path("", views.home, name="home"),
    path("scan/", views.upload, name="upload"),
    re_path(rf"^scan/review/{REVIEW_ID}/$", views.verify, name="verify"),
    re_path(rf"^scan/result/{REVIEW_ID}/$", views.result, name="result"),
    re_path(rf"^scan/result/{REVIEW_ID}/scope/$", views.scope, name="scope"),
    re_path(rf"^scan/review/{REVIEW_ID}/add/$", views.add_images, name="add_images"),
    re_path(rf"^scan/review/{REVIEW_ID}/image/(?P<index>[0-3])\.jpg$", views.preview_image, name="preview"),
    path("lookup/", views.manual, name="manual"),
    path("catalog/", views.recall_list, name="recall_list"),
    re_path(r"^catalog/(?P<record_id>[A-Za-z0-9_-]{1,40})/$", views.recall_detail, name="recall_detail"),
]
