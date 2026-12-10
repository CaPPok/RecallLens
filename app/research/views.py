"""Research source availability; detailed analyses follow in T1.04/T1.06."""
from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.shortcuts import render
from PIL import Image

from . import artifacts


NAVIGATION = (
    ('index', 'Tổng quan dữ liệu'),
    ('data_quality', 'Chất lượng dữ liệu'),
    ('eda', 'Khám phá dữ liệu'),
    ('evaluation', 'Đánh giá mô hình'),
)
IMAGE_TYPES = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp'}
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp'}


def _page(request, name, description, sources):
    return render(request, f'research/{name}.html', {
        'nav_active': 'research', 'research_active': name,
        'page_title': dict(NAVIGATION)[name], 'description': description,
        'research_navigation': NAVIGATION, 'sources': sources,
    })


def index(request):
    return _page(request, 'index',
                 'Nguồn dữ liệu và phạm vi nghiên cứu của RecallLens.',
                 [artifacts.load_json('metrics/recall/summary.json')])


def data_quality(request):
    return _page(request, 'data_quality',
                 'Các nguồn kiểm tra độ đầy đủ và chất lượng hồ sơ thu hồi.',
                 [artifacts.load_csv('metrics/recall/field_completeness.csv')])


def eda(request):
    return _page(request, 'eda',
                 'Nguồn hình phân tích hồ sơ thu hồi, ảnh và nhãn.',
                 [artifacts.list_files('figures/recall'),
                  artifacts.list_files('figures/vifoodlabel')])


def evaluation(request):
    return _page(request, 'evaluation',
                 'Nguồn kết quả đối sánh M0–M2; không suy ra độ chính xác đầu-cuối.',
                 [artifacts.load_csv('metrics/matching/summary.csv')])


def figure(request, name):
    """Serve only existing raster images within the figures allowlist."""
    listing = artifacts.list_files('figures')
    rel = f'figures/{name}'
    if (listing.status != 'ok' or rel not in listing.data
            or PurePosixPath(name).suffix.lower() not in IMAGE_SUFFIXES):
        raise Http404('Không tìm thấy hình nghiên cứu.')
    stream = None
    try:
        stream = artifacts.resolve_path(rel).open('rb')
        with Image.open(stream) as picture:
            mime_type = IMAGE_TYPES.get(picture.format)
            if mime_type is None:
                raise ValueError('Unsupported image format')
            picture.verify()
        stream.seek(0)
        response = FileResponse(stream, content_type=mime_type)
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    except (OSError, ValueError, Image.DecompressionBombError):
        if stream is not None:
            stream.close()
        raise Http404('Không đọc được hình nghiên cứu.') from None
