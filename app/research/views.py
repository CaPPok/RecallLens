"""Read-only research pages and allowlisted figures."""
import json
from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.shortcuts import render
from PIL import Image

from . import artifacts, dashboard, figures


NAVIGATION = (
    ('index', 'Tổng quan'), ('data_quality', 'Chất lượng dữ liệu'),
    ('eda', 'Phân tích EDA'), ('evaluation', 'Mô hình & Đánh giá'),
)
IMAGE_TYPES = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp'}
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp'}


def _page(request, name, description, sources, **context):
    return render(request, f'research/{name}.html', {
        'nav_active': 'research', 'research_active': name,
        'page_title': dict(NAVIGATION)[name], 'description': description,
        'research_navigation': NAVIGATION, 'sources': sources, **context,
    })


def index(request):
    snap = dashboard.snapshot()
    recall = dashboard.summary('recall')
    images = dashboard.summary('vifoodlabel')
    protocol = artifacts.load_json('metrics/matching/protocol.json')
    matching = artifacts.load_csv('metrics/matching/summary.csv')
    mini = dashboard.summary('e2e_mini_v1')
    cards = [('Bản ghi thu hồi', snap['total']), ('Bản ghi clean', snap['counts']['clean']),
             ('Ảnh ViFoodLabel V2', (images.data or {}).get('valid_images')),
             ('Ca benchmark văn bản', protocol.data.get('cases') if isinstance(protocol.data, dict) else None)]
    return _page(request, 'index', 'Dữ liệu nào giúp phân biệt đúng sản phẩm và đúng lô thu hồi?',
                 [recall, images, protocol, matching, mini], snap=snap, cards=cards, recall=recall.data,
                 images=images.data, matching=dashboard.matching_rows(matching), mini=mini.data)


def data_quality(request):
    specs = [
        ('recall/field_completeness', 'Mức đầy đủ trong tập chính',
         [('field', 'Trường'), ('available', 'Có giá trị'), ('missing', 'Thiếu'), ('available_pct', 'Đầy đủ (%)')]),
        ('recall/quality_flag', 'Cờ chất lượng trong tập chính', [('quality_flag', 'Cờ nguồn'), ('count', 'Số dòng')]),
        ('vifoodlabel/label_completeness', 'Độ đầy đủ nhãn ảnh', [('field', 'Trường'), ('present', 'Có nội dung'), ('missing', 'Thiếu')]),
        ('vifoodlabel/date_states', 'Trạng thái nhãn ngày', [('state', 'Trạng thái'), ('mfg_date', 'NSX'), ('expiry_date', 'HSD')]),
    ]
    sources, tables = [], []
    for path, title, columns in specs:
        source = artifacts.load_csv(f'metrics/{path}.csv')
        sources.append(source)
        tables.append(dashboard.table(title, source, columns))
    recall, charts = dashboard.gallery('recall', figures.QUALITY)
    images, labels = dashboard.gallery('vifoodlabel', figures.LABELS)
    return _page(request, 'data_quality', 'Từ dòng nguồn và nhãn ảnh đến dữ liệu có thể đối chiếu.',
                 sources + [recall, images], snap=dashboard.snapshot(), tables=tables, charts=charts + labels)


def eda(request):
    recall, charts = dashboard.gallery('recall', figures.RECALL)
    images, photos = dashboard.gallery('vifoodlabel', figures.IMAGES)
    recall_stats = dashboard.summary('recall')
    image_stats = dashboard.summary('vifoodlabel')
    return _page(request, 'eda', 'Khảo sát hai tập dữ liệu để chọn khóa đối sánh và nhận biết giới hạn của ảnh.',
                 [recall, images, recall_stats, image_stats], charts=charts, photos=photos,
                 recall=recall_stats.data, images=image_stats.data)


def evaluation(request):
    summary = artifacts.load_csv('metrics/matching/summary.csv')
    protocol = artifacts.load_json('metrics/matching/protocol.json')
    scenarios = artifacts.load_csv('metrics/matching/by_scenario.csv')
    errors = artifacts.load_csv('metrics/matching/errors_and_abstentions.csv')
    mini = dashboard.summary('e2e_mini_v1')
    rows = dashboard.matching_rows(summary)
    examples = dashboard.matching_rows(errors)[:6]
    original, plots = dashboard.gallery('matching', [
        ('test_metrics', 'Biểu đồ DSC có thêm nhánh oracle', 'tỷ lệ từ 0 đến 1 trên tập test',
         'Cột M2_ORACLE_ASSISTED dùng ground truth để điền trường thiếu. Chỉ ba cột M0–M2 là kết quả tự động.'),
    ])
    return _page(request, 'evaluation', 'Kết quả đối sánh trên benchmark văn bản có kiểm soát.',
                 [summary, protocol, scenarios, errors, mini, original], protocol=protocol.data, original=plots,
                 metrics=dashboard.table('Kết quả trên tập test', summary, dashboard.METRICS, rows),
                 by_method={row['method']: row for row in rows}, chart_rows=rows,
                 chart_titles=('Bao phủ, phát hiện và cảnh báo nhầm', 'Quyết định và xác minh theo nhãn'),
                 scenarios=dashboard.table('Kết quả theo kịch bản', scenarios,
                 [('scenario', 'Kịch bản'), *dashboard.METRICS[:8]], dashboard.matching_rows(scenarios)),
                 examples=dashboard.table('Ví dụ lỗi và ca cần xác minh', errors,
                 [('case_id', 'Ca'), ('truth', 'Nhãn'), ('method', 'Phương pháp'), ('status', 'Kết quả'),
                  ('reason', 'Lý do')], examples),
                 mini=json.dumps(mini.data, ensure_ascii=False, indent=2) if mini.data and mini.data.get('n') else None)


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
