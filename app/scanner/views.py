"""Views của scanner. Không import ``src``; mọi truy cập engine/dữ liệu qua ``services``."""

from __future__ import annotations

from django.core.exceptions import ImproperlyConfigured
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from . import presentation as P
from . import services
from .forms import MAX_FILE_BYTES, MAX_FILES, ManualLookupForm, UploadForm, VerificationForm

SESSION_KEY = "scanner_scans"
SESSION_LIMIT = 20
PAGE_SIZE = 20


def _base_context(nav: str, **extra) -> dict:
    return {"nav_active": nav, **extra}


def _error_context(exc: services.ScannerServiceError) -> dict:
    return {"error_status": P.status_display("ERROR"), "error_message": exc.user_message}


def _expired(request):
    return render(request, "scanner/expired.html", _base_context("scan"), status=404)


def _close_uploads(request) -> None:
    # Django cũng tự đóng khi kết thúc request; đóng sớm để file tạm (>2.5 MB) bị xóa ngay.
    for f in request.FILES.getlist("images"):
        f.close()


# --------------------------------------------------------------------------- Phiên thuộc về ai


def _session(request):
    session = getattr(request, "session", None)
    if session is None:
        raise ImproperlyConfigured("scanner cần django.contrib.sessions.middleware.SessionMiddleware.")
    return session


def _remember(request, review_id: str) -> None:
    session = _session(request)
    ids = [review_id] + [i for i in session.get(SESSION_KEY, []) if i != review_id]
    session[SESSION_KEY] = ids[:SESSION_LIMIT]


def _owned_scan(request, review_id: str):
    """Chỉ trả phiên kiểm tra do chính session này tạo; còn lại coi như không tồn tại."""
    if review_id not in _session(request).get(SESSION_KEY, []):
        return None
    return services.get_scan(review_id)


# --------------------------------------------------------------------------- Trang chủ


@require_GET
def home(request):
    ctx = _base_context("home", disclaimer=P.disclaimer(services.engine_snapshot()))
    try:
        stats = services.recall_stats()
        ctx.update(stats=stats, snapshot_label=P.format_date(stats["snapshot"]))
    except services.ScannerServiceError as exc:
        ctx.update(_error_context(exc))
    return render(request, "scanner/home.html", ctx)


# --------------------------------------------------------------------------- Upload


def _upload_ctx(form, max_files: int) -> dict:
    return {"form": form, "max_files": max_files, "max_bytes": MAX_FILE_BYTES,
            "max_mb": MAX_FILE_BYTES // (1024 * 1024)}


@require_http_methods(["GET", "POST"])
def upload(request):
    form = UploadForm(request.POST, request.FILES) if request.method == "POST" else UploadForm()
    ctx = _base_context("scan", **_upload_ctx(form, MAX_FILES))
    if request.method == "POST":
        try:
            if form.is_valid():
                try:
                    scan = services.analyze_upload(form.cleaned_data["images"])
                except services.ScannerServiceError as exc:
                    return render(request, "scanner/upload.html", {**ctx, **_error_context(exc)},
                                  status=exc.http_status)
                _remember(request, scan.id)
                return redirect("scanner:verify", review_id=scan.id)
        finally:
            _close_uploads(request)
        return render(request, "scanner/upload.html", ctx, status=400)
    return render(request, "scanner/upload.html", ctx)


@require_http_methods(["GET", "POST"])
def add_images(request, review_id: str):
    """Chụp thêm ảnh trong cùng phiên (tổng tối đa 4); chỉ OCR ảnh mới."""
    scan = _owned_scan(request, review_id)
    if scan is None or scan.origin != "ocr":
        return _expired(request)
    remaining = scan.remaining_images
    form = UploadForm(request.POST, request.FILES, max_files=remaining) if request.method == "POST" \
        else UploadForm(max_files=remaining)
    ctx = _base_context("scan", scan=scan, adding=True, **_upload_ctx(form, remaining))
    if remaining == 0:
        return render(request, "scanner/upload.html", {**ctx, "full": True}, status=400 if request.method == "POST" else 200)
    if request.method == "POST":
        try:
            if form.is_valid():
                try:
                    services.add_images(scan, form.cleaned_data["images"])
                except services.ScannerServiceError as exc:
                    return render(request, "scanner/upload.html", {**ctx, **_error_context(exc)},
                                  status=exc.http_status)
                return redirect(reverse("scanner:verify", kwargs={"review_id": scan.id}) + "#rl-ocr-view")
        finally:
            _close_uploads(request)
        return render(request, "scanner/upload.html", ctx, status=400)
    return render(request, "scanner/upload.html", ctx)


@require_GET
def preview_image(request, review_id: str, index: int):
    """Ảnh xem trước của phiên; chỉ cho session đã tạo phiên. Không cache ở trình duyệt/proxy."""
    scan = _owned_scan(request, review_id)
    image = next((i for i in scan.images if i.index == int(index)), None) if scan else None
    if image is None:
        raise Http404("Không có ảnh.")
    resp = HttpResponse(image.preview, content_type="image/jpeg")
    resp["Cache-Control"] = "no-store, private"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


# --------------------------------------------------------------------------- Xác minh


def _field_rows(form: VerificationForm, fields: dict) -> list[dict]:
    rows = []
    for k in services.FIELDS:
        f = fields.get(k) or {}
        state = f.get("state", "MISSING")
        state_label, state_tone = P.field_state(state)
        suggestions = list(f.get("suggestions") or []) + [c["value"] for c in f.get("candidates") or []
                                                          if state == "AMBIGUOUS"]
        rows.append({
            "key": k,
            "field": form[k],
            "confirm": form[f"confirm_{k}"] if f"confirm_{k}" in form.fields else None,
            "state_label": state_label,
            "state_tone": state_tone,
            "has_ocr": bool(fields),
            "hint": P.field_hint(k, state) if fields else "",
            "suggestions": list(dict.fromkeys(s for s in suggestions if s)),
            "raw": [r for r in f.get("raw") or [] if r],
        })
    return rows


def _ocr_view(scan) -> dict:
    """Ảnh + dòng OCR cho trang xác minh (A1)."""
    if scan.origin != "ocr":
        return {}
    lines = services.ocr_line_options(scan)
    for line in lines:
        line["role"] = line["roles"][0] if line["roles"] else ("suggested" if line["suggested"] else "other")
        line["role_labels"] = [P.FIELD_SHORT_LABELS[r] for r in line["roles"] if r in P.FIELD_SHORT_LABELS]
    images = [{
        "index": img.index,
        "number": img.index + 1,
        "url": reverse("scanner:preview", kwargs={"review_id": scan.id, "index": img.index}),
        "width": img.preview_size[0], "height": img.preview_size[1],
        "ocr_width": img.ocr_size[0], "ocr_height": img.ocr_size[1],
        "seconds": img.seconds,
        "lines": [line for line in lines if line["image_index"] == img.index],
    } for img in scan.images]
    return {
        "ocr_images": images,
        "ocr_lines": lines,
        "line_fill": {str(line["index"]): line["fill"] for line in lines},
        "fill_short_labels": [(k, P.FIELD_SHORT_LABELS[k]) for k in services.FILLABLE_FIELDS],
    }


def _choice_context(scan) -> dict:
    """Câu hỏi chọn mã lô khi kết quả UNCERTAIN có ứng viên gần giống (A2)."""
    if not scan.decision or scan.decision.get("status") != "UNCERTAIN":
        return {}
    current = str(scan.query.get("batch_number") or "")
    choices = P.batch_choices(current, scan.candidates)
    if not choices:
        return {}
    return {"batch_choices": choices, "batch_current": current,
            "batch_current_diff": choices[0]["current_diff"] if current else [],
            "batch_choice_values": list(dict.fromkeys(c["value"] for c in choices))}


@require_http_methods(["GET", "POST"])
def verify(request, review_id: str):
    scan = _owned_scan(request, review_id)
    if scan is None:
        return _expired(request)
    form_cls = ManualLookupForm if scan.origin == "manual" else VerificationForm
    kwargs = {} if scan.origin == "manual" else {"ocr_fields": scan.fields}
    ctx = _base_context("scan" if scan.origin == "ocr" else "lookup", scan=scan,
                        **_ocr_view(scan), **_choice_context(scan))
    ocr_fields = scan.fields if scan.origin == "ocr" else {}  # tra cứu thủ công: không có trạng thái/gợi ý OCR

    if request.method == "POST":
        form = form_cls(request.POST, **kwargs)
        if form.is_valid():
            try:
                services.rematch(scan, form.corrections(), form.scope_verified())
            except services.ScannerServiceError as exc:
                ctx.update(_error_context(exc))
                return render(request, "scanner/verify.html",
                              {**ctx, "form": form, "rows": _field_rows(form, ocr_fields)}, status=exc.http_status)
            return redirect("scanner:result", review_id=scan.id)
        status = 400
    else:
        # Hiện lại giá trị đã sửa lần trước; các ô xác nhận luôn để trống.
        ocr_values = form_cls(**kwargs).ocr_values
        initial = {k: scan.corrections.get(k, ocr_values[k]) for k in services.FIELDS}
        form = form_cls(initial=initial, **kwargs)
        status = 200
    return render(request, "scanner/verify.html",
                  {**ctx, "form": form, "rows": _field_rows(form, ocr_fields)}, status=status)


# --------------------------------------------------------------------------- Kết quả


def _used_values(scan) -> list[dict]:
    rows = []
    for k in services.FIELDS:
        value = str(scan.query.get(k, "") or "")
        if k in scan.corrections:
            ocr = str((scan.fields.get(k) or {}).get("value") or "")
            source = "USER_CONFIRMED" if value and value == ocr else "USER_INPUT"
        else:
            source = "OCR" if value else ""
        rows.append({"label": P.FIELD_LABELS[k], "value": value, "source": P.VALUE_SOURCES[source]})
    return rows


@require_GET
def result(request, review_id: str):
    scan = _owned_scan(request, review_id)
    if scan is None or scan.decision is None:
        return _expired(request)
    decision = scan.decision
    shown = {r.get("record_id") for r in scan.evidence}
    # Ứng viên gần giống chỉ để gợi ý kiểm tra lại khi UNCERTAIN; bỏ hồ sơ đã hiện ở phần bằng chứng.
    candidates = [r for r in scan.candidates if r.get("record_id") not in shown] \
        if decision.get("status") == "UNCERTAIN" else []
    ctx = _base_context(
        "scan" if scan.origin == "ocr" else "lookup",
        scan=scan,
        status=P.status_display(decision.get("status")),
        reason=P.reason_display(decision.get("reason")),
        reason_code=decision.get("reason", ""),
        fields_to_check=P.fields_to_check(decision.get("reason")),
        evidence=[P.evidence_view(r) for r in scan.evidence],
        candidates=[P.evidence_view(r) for r in candidates],
        has_batch_choices=bool(_choice_context(scan)),
        used_values=_used_values(scan),
        disclaimer=P.disclaimer(scan.snapshot),
        snapshot_label=P.format_date(scan.snapshot),
    )
    return render(request, "scanner/result.html", ctx)


# --------------------------------------------------------------------------- Tra cứu thủ công


@require_http_methods(["GET", "POST"])
def manual(request):
    form = ManualLookupForm(request.POST) if request.method == "POST" else ManualLookupForm()
    ctx = _base_context("lookup", form=form, rows=_field_rows(form, {}))
    if request.method == "POST":
        if form.is_valid():
            try:
                scan = services.manual_lookup(form.corrections(), form.scope_verified())
            except services.ScannerServiceError as exc:
                return render(request, "scanner/manual.html", {**ctx, **_error_context(exc)}, status=exc.http_status)
            _remember(request, scan.id)
            return redirect("scanner:result", review_id=scan.id)
        return render(request, "scanner/manual.html", ctx, status=400)
    return render(request, "scanner/manual.html", ctx)


# --------------------------------------------------------------------------- Danh mục thu hồi (đọc)


def _multi(request, name: str, allowed) -> list[str]:
    return [v for v in request.GET.getlist(name) if v in allowed]


@require_GET
def recall_list(request):
    ctx = _base_context("recalls")
    try:
        facets = services.recall_facets()
        q = request.GET.get("q", "").strip()[:100]
        groups = _multi(request, "group", services.GROUPS)
        scopes = _multi(request, "scope", facets["scopes"])
        authorities = _multi(request, "authority", facets["authorities"])
        rows = services.search_recalls(q, groups, scopes, authorities)
        total = len(services.recall_records())
    except services.ScannerServiceError as exc:
        return render(request, "scanner/recall_list.html", {**ctx, **_error_context(exc)}, status=exc.http_status)

    page = Paginator(rows, PAGE_SIZE).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    ctx.update(
        page=page,
        records=[P.record_row(r) for r in page.object_list],
        q=q, groups=groups, scopes=scopes, authorities=authorities,
        group_options=[(g, P.group_label(g)[0]) for g in services.GROUPS],
        scope_options=[(s, P.SCOPE_LABELS.get(s, s)) for s in facets["scopes"]],
        authority_options=facets["authorities"],
        querystring=params.urlencode(),
        result_count=len(rows), total=total,
        review_note=P.REVIEW_NOTE,
        snapshot_label=P.format_date(services.engine_snapshot()),
    )
    return render(request, "scanner/recall_list.html", ctx)


@require_GET
def recall_detail(request, record_id: str):
    try:
        record = services.find_recall(record_id)
        if record is None:
            raise Http404("Không có hồ sơ.")
        related = services.related_recalls(record)
    except services.ScannerServiceError as exc:
        return render(request, "scanner/recall_detail.html", {**_base_context("recalls"), **_error_context(exc)},
                      status=exc.http_status)
    view = P.record_row(record)
    return render(request, "scanner/recall_detail.html", _base_context(
        "recalls",
        record=view,
        detail_rows=[(label, value) for label, value in P.record_detail(record) if value],
        same_name=[P.record_row(r) for r in related["same_name"]],
        same_batch=[P.record_row(r) for r in related["same_batch"]],
        review_note=P.REVIEW_NOTE,
        snapshot_label=P.format_date(services.engine_snapshot()),
    ))
