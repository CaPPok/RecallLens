"""Temporary stub views from the T3.02 skeleton. TV4 (Tiên) replaces them in T4.01."""
from django.http import HttpResponse


def home(request):
    return HttpResponse('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width, initial-scale=1">'
                        '<title>RecallLens</title></head><body><h1>RecallLens</h1>'
                        '<p>Khung tạm (T3.02). Giao diện quét ảnh do TV4 làm ở T4.01.</p></body></html>')
