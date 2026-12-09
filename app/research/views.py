"""Temporary stub view from the T3.02 skeleton. TV1 (Hội) replaces it in T1.02."""
from django.http import HttpResponse


def index(request):
    return HttpResponse('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width, initial-scale=1">'
                        '<title>Nghiên cứu · RecallLens</title></head><body><h1>Nghiên cứu</h1>'
                        '<p>Khung tạm (T3.02). Trang Research do TV1 làm ở T1.02.</p></body></html>')
