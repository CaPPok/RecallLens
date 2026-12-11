"""Views của scanner. Không import ``src``; mọi truy cập engine/dữ liệu qua ``services``."""

from __future__ import annotations

from django.core.exceptions import ImproperlyConfigured
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import messages as P
from . import services
from .engine_client import EngineError
from .forms import ManualLookupForm, UploadForm, VerificationForm

PAGE_SIZE = 20
NOTICE_STRIP_DAYS = 7


def _notice_strip(records: list[dict]) -> list[dict]:
    """Dải ngày trên trang chủ: tối đa 7 ngày ban hành văn bản gần nhất CÓ trong dữ liệu (không phải lịch).

    Mỗi ngày kèm số dòng hồ sơ thật; ngày mới nhất được tô. Không có ngày nào thì trả danh sách rỗng.
    """
    counts: dict[str, int] = {}
    for r in records:
        iso = (r.get("notice_date_norm") or r.get("notice_date") or "").strip()
        if len(iso) == 10 and iso[4] == "-" and iso[7] == "-":
            counts[iso] = counts.get(iso, 0) + 1
    days = sorted(counts)[-NOTICE_STRIP_DAYS:]
    return [{"iso": d, "day": d[8:10], "month": f"Th{int(d[5:7])}", "year": d[:4], "label": P.format_date(d),
             "rows": counts[d], "latest": d == days[-1]} for d in days]


def _base_context(nav: str, **extra) -> dict:
    return {"nav_active": nav, **extra}


def _error_context(exc: EngineError) -> dict:
    """Lỗi kỹ thuật: thẻ ERROR riêng, không mang nhãn nào trong ba trạng thái (AGENTS.md quy tắc 1)."""
    return {"error_status": P.status_display("ERROR"), "error_message": P.engine_error_display(exc.code)[1],
            "error_code": exc.code}


def _error_http(exc: EngineError) -> int:
    return P.engine_error_display(exc.code)[0]


def _expired(request):
    return render(request, "scanner/expired.html", _base_context("scan"), status=404)


def _close_uploads(request) -> None:
    # Django cũng tự đóng khi kết thúc request; đóng sớm để file tạm (>2.5 MB) bị xóa ngay.
    for f in request.FILES.getlist("images"):
        f.close()


# --------------------------------------------------------------------------- Review thuộc về session nào


def _session(request):
    session = getattr(request, "session", None)
    if session is None:
        raise ImproperlyConfigured("scanner cần django.contrib.sessions.middleware.SessionMiddleware.")
    return session


def _owned_scan(request, review_id: str):
    """Chỉ trả review do chính session này tạo (trạng thái review nằm trong session); hết TTL thì None."""
    return services.load_scan(_session(request), review_id)


# --------------------------------------------------------------------------- Trang chủ


@require_GET
def home(request):
    ctx = _base_context(
        "home",
        disclaimer=P.disclaimer(services.data_label()),
        max_files=services.max_images(),
        max_bytes=services.max_image_bytes(),
        max_mb=services.max_image_bytes() // (1024 * 1024),
    )
    try:
        stats = services.recall_stats()
        records = services.recall_records()
        recent_recalls = [P.record_row(r) for r in records[:3]]
        ctx.update(
            stats=stats,
            notice_days=_notice_strip(records),
            recent_recalls=recent_recalls,
            snapshot_label=P.format_date(stats["snapshot"]),
        )
    except EngineError as exc:
        ctx.update(_error_context(exc))
    return render(request, "scanner/home.html", ctx)


# --------------------------------------------------------------------------- Upload


def _upload_ctx(form, max_files: int) -> dict:
    return {"form": form, "max_files": max_files, "max_bytes": services.max_image_bytes(),
            "max_mb": services.max_image_bytes() // (1024 * 1024), "ttl_min": services.ttl_seconds() // 60}


@require_http_methods(["GET", "POST"])
def upload(request):
    form = UploadForm(request.POST, request.FILES) if request.method == "POST" else UploadForm()
    ctx = _base_context("scan", **_upload_ctx(form, services.max_images()))
    if request.method == "POST":
        try:
            if form.is_valid():
                try:
                    scan = services.analyze_upload(form.cleaned_data["images"])
                except EngineError as exc:
                    return render(request, "scanner/upload.html", {**ctx, **_error_context(exc)},
                                  status=_error_http(exc))
                services.save_scan(_session(request), scan)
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
                except EngineError as exc:
                    return render(request, "scanner/upload.html", {**ctx, **_error_context(exc)},
                                  status=_error_http(exc))
                services.save_scan(_session(request), scan)
                return redirect(reverse("scanner:verify", kwargs={"review_id": scan.id}) + "#rl-ocr-view")
        finally:
            _close_uploads(request)
        return render(request, "scanner/upload.html", ctx, status=400)
    return render(request, "scanner/upload.html", ctx)


@require_GET
def preview_image(request, review_id: str, index: int):
    """Ảnh xem trước của phiên; chỉ cho session đã tạo phiên. Không cache ở trình duyệt/proxy."""
    scan = _owned_scan(request, review_id)
    path = services.preview_path(scan, int(index)) if scan else None
    if path is None:
        raise Http404("Không có ảnh.")
    resp = FileResponse(open(path, "rb"), content_type="image/jpeg")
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
        # Ứng viên của engine chỉ là gợi ý để bấm chọn (không điền sẵn, không tick): với AMBIGUOUS và với
        # REVIEW_UNPARSED (thấy nhãn nhưng value rỗng; giá trị ở dòng kế có thể của nhãn khác, hợp đồng mục 3.2).
        suggestions = list(f.get("suggestions") or []) + [c.get("value") for c in f.get("candidates") or []
                                                           if state in services.CANDIDATE_SUGGESTION_STATES]
        rows.append({
            "key": k,
            "field": form[k],
            "state_label": state_label,
            "state_tone": state_tone,
            "has_ocr": bool(fields),
            "hint": P.field_hint(k, state) if fields else "",
            "suggestions": list(dict.fromkeys(P.display_value(k, s) for s in suggestions if s)),
            "tentative": state == "REVIEW_UNPARSED",
            "is_date": k in P.DATE_FIELDS,  # ô chữ dd/mm/yyyy kèm nút lịch (verify.js)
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
        line["tentative_labels"] = [P.FIELD_SHORT_LABELS[r] for r in line["tentative"] if r in P.FIELD_SHORT_LABELS]
    images = [{
        "index": img.index,
        "number": img.index + 1,
        "url": reverse("scanner:preview", kwargs={"review_id": scan.id, "index": img.index}),
        "width": img.preview_size[0], "height": img.preview_size[1],
        "ocr_width": img.ocr_size[0], "ocr_height": img.ocr_size[1],
        "lines": [line for line in lines if line["image_index"] == img.index],
    } for img in scan.images]
    return {
        "ocr_images": images,
        "ocr_lines": lines,
        "line_fill": {str(line["index"]): {k: P.display_value(k, v) for k, v in line["fill"].items()} for line in lines},
        "fill_short_labels": [(k, P.FIELD_SHORT_LABELS[k]) for k in services.FILLABLE_FIELDS],
    }


def _current_value(scan, key: str) -> str:
    """Giá trị đang dùng cho một trường: giá trị người dùng nhập/sửa, không có thì giá trị OCR."""
    return str(scan.corrections.get(key) or (scan.fields.get(key) or {}).get("value") or "")


def _choice_context(scan) -> dict:
    """Câu hỏi chọn mã lô khi kết quả UNCERTAIN có ứng viên gần giống (A2)."""
    if not scan.decision or scan.decision.get("status") != "UNCERTAIN":
        return {}
    current = _current_value(scan, "batch_number")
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
                services.rematch(scan, form.corrections(), form.confirmations())
            except EngineError as exc:
                ctx.update(_error_context(exc))
                return render(request, "scanner/review.html",
                              {**ctx, "form": form, "rows": _field_rows(form, ocr_fields)}, status=_error_http(exc))
            services.save_scan(_session(request), scan)
            return redirect("scanner:result", review_id=scan.id)
        status = 400
    else:
        # Hiện lại giá trị đã sửa lần trước; không có trạng thái xác nhận nào được điền sẵn (v0.8: chỉ có nút bấm).
        ocr_values = form_cls(**kwargs).ocr_values
        initial = {k: scan.corrections.get(k, ocr_values[k]) for k in services.FIELDS}
        form = form_cls(initial=initial, **kwargs)
        status = 200
    return render(request, "scanner/review.html",
                  {**ctx, "form": form, "rows": _field_rows(form, ocr_fields)}, status=status)


# --------------------------------------------------------------------------- Kết quả


def _used_values(scan) -> list[dict]:
    rows = []
    for k in services.FIELDS:
        value = _current_value(scan, k)
        if k in scan.corrections:
            source = "USER_INPUT"
        else:
            source = "OCR" if value and scan.origin == "ocr" else ""
        rows.append({"key": k, "label": P.FIELD_LABELS[k], "value": P.display_value(k, value),
                     "source": P.VALUE_SOURCES[source]})
    return rows


def _comparison_rows(scan, ref_record: dict | None) -> list[dict]:
    """Bảng đối chiếu 2 cột (hiển thị): Thông tin trên bao bì vs. Hồ sơ thu hồi."""
    if not ref_record:
        return []
    record_map = {
        "product_name": ref_record.get("product_name", ""),
        "batch_number": ref_record.get("batch_number", ""),
        "manufacture_date": ref_record.get("manufacture_date", ""),
        "expiry_date": ref_record.get("expiry_date", ""),
        "package_size": ref_record.get("package_size", ""),
    }
    rows = []
    for k in services.FIELDS:
        pkg = P.display_value(k, _current_value(scan, k).strip())
        rec = P.display_value(k, str(record_map.get(k, "") or "").strip())
        if not pkg and not rec:
            continue
        if pkg and rec:
            if pkg == rec:
                match_state, match_label = "exact", "Khớp"
            elif pkg.casefold() == rec.casefold() or pkg.casefold() in rec.casefold() or rec.casefold() in pkg.casefold():
                match_state, match_label = "partial", "Gần giống"
            else:
                match_state, match_label = "diff", "Khác"
        else:
            match_state, match_label = "empty", "Thiếu"
        rows.append({
            "key": k,
            "label": P.FIELD_LABELS[k],
            "is_mono": k in ("batch_number", "manufacture_date", "expiry_date"),
            "package_val": pkg,
            "record_val": rec,
            "match_state": match_state,
            "match_label": match_label,
        })
    rows.append(_scope_comparison_row(scan, ref_record))
    return rows


# Câu trả lời phạm vi (hợp đồng v0.8, mục 4.8) -> (match_state, ký hiệu) của dòng Phạm vi; chỉ là nhãn hiển thị.
_SCOPE_ROW_STATES = {"APPLIES": ("scope_applies", "✓"), "NOT_APPLICABLE": ("scope_not_applicable", "✗"),
                     "UNKNOWN": ("scope_unknown", "?")}


def _scope_comparison_row(scan, ref_record: dict) -> dict:
    """Dòng «Phạm vi» của bảng so sánh: không so chữ được, chỉ nêu câu trả lời của người dùng cho ĐÚNG hồ sơ đang so.

    Câu trả lời chỉ được dùng khi gắn với record_id của hồ sơ này và phiên bản dữ liệu hiện tại; câu trả lời cho hồ
    sơ khác hoặc chưa trả lời -> «Chưa xác nhận». Cột hồ sơ lấy nguyên phạm vi và điều kiện của hồ sơ, không suy diễn.
    Để bảng không trông «khớp hết» khi kết quả còn chờ xác nhận phạm vi."""
    answer = scan.scope_answer or {}
    bound = answer.get("record_id") == ref_record.get("record_id") and answer.get("dataset_version") == scan.data_version
    code = answer.get("answer") if bound else None
    label = P.SCOPE_ANSWER_LABELS.get(code, "Chưa xác nhận")
    match_state, symbol = _SCOPE_ROW_STATES.get(code, ("scope_pending", "?"))
    return {
        "key": "scope",
        "label": "Phạm vi",
        "is_mono": False,
        "package_val": label,
        "record_val": " – ".join(p for p in (ref_record.get("scope_label", ""), ref_record.get("conditions", "")) if p),
        "match_state": match_state,
        "match_label": f"{symbol} {label}",
    }


def _scope_context(scan) -> dict:
    """Câu hỏi phạm vi (hợp đồng v0.8, mục 4.8): chỉ khi kết quả hỏi phạm vi của ĐÚNG một hồ sơ đang hiện.

    Câu hỏi ghép từ điều kiện có trong hồ sơ (không suy diễn); câu trả lời gắn record_id + phiên bản dữ liệu."""
    target = services.scope_target(scan)
    if target is None:
        missing = services.scope_unanswerable(scan)
        return {"scope_missing": {"record": P.evidence_view(missing), "record_id": missing.get("record_id", "")}} \
            if missing else {}
    answer = (scan.scope_answer or {})
    current = answer.get("answer") if answer.get("record_id") == target.get("record_id") else ""
    return {"scope_ask": {
        **P.scope_question(target),
        "record": P.evidence_view(target),
        "record_id": target.get("record_id", ""),
        "dataset_version": scan.data_version,
        "current": current,
        "choices": [(k, label) for k, label in P.SCOPE_ANSWER_LABELS.items()],
    }}


def _scope_label(scan) -> str:
    answer = scan.scope_answer or {}
    if not answer:
        return "Chưa trả lời"
    return f"{P.SCOPE_ANSWER_LABELS.get(answer.get('answer'), 'Chưa trả lời')} (hồ sơ {answer.get('record_id')})"


@require_POST
def scope(request, review_id: str):
    """Ghi câu trả lời Phù hợp / Không phù hợp / Chưa xác định cho hồ sơ đang hiện rồi đối chiếu lại.

    Chỉ POST (CSRF). Câu trả lời không khớp hồ sơ hoặc phiên bản dữ liệu đang hiện thì bị bỏ qua (400), kết quả
    giữ nguyên. Lỗi kỹ thuật hiện thẻ lỗi, không bao giờ thành kết quả."""
    scan = _owned_scan(request, review_id)
    if scan is None:
        return _expired(request)
    try:
        services.answer_scope(scan, request.POST.get("record_id", ""), request.POST.get("dataset_version", ""),
                              request.POST.get("answer", ""))
    except ValueError as exc:
        return _render_result(request, scan, scope_error=str(exc), status=400)
    except EngineError as exc:
        return render(request, "scanner/scope_error.html",
                      _base_context("scan" if scan.origin == "ocr" else "lookup", scan=scan, **_error_context(exc)),
                      status=_error_http(exc))
    services.save_scan(_session(request), scan)
    return redirect("scanner:result", review_id=scan.id)


@require_GET
def result(request, review_id: str):
    scan = _owned_scan(request, review_id)
    if scan is None:
        return _expired(request)
    if scan.decision is None:  # chưa gửi xác minh: chưa có kết quả đối chiếu
        return redirect("scanner:verify", review_id=scan.id)
    return _render_result(request, scan)


def _render_result(request, scan, status: int = 200, **extra):
    decision = scan.decision
    shown = {r.get("record_id") for r in scan.evidence}
    # Ứng viên gần giống chỉ để gợi ý kiểm tra lại khi UNCERTAIN; bỏ hồ sơ đã hiện ở phần bằng chứng.
    candidates = [r for r in scan.candidates if r.get("record_id") not in shown] \
        if decision.get("status") == "UNCERTAIN" else []
    evidence_views = [P.evidence_view(r) for r in scan.evidence]
    candidate_views = [P.evidence_view(r) for r in candidates]
    # Hồ sơ cùng số lô (hợp đồng 4.7): chỉ tham khảo khi chưa MATCHED; bỏ hồ sơ đã hiện ở bằng chứng/ứng viên.
    listed = shown | {r.get("record_id") for r in candidates}
    batch_refs = [P.evidence_view(r) for r in scan.batch_references if r.get("record_id") not in listed] \
        if decision.get("status") != "MATCHED" else []
    compare_ref = evidence_views[0] if evidence_views else (candidate_views[0] if candidate_views else None)
    used = _used_values(scan)
    by_key = {v["key"]: v for v in used}
    ctx = _base_context(
        "scan" if scan.origin == "ocr" else "lookup",
        scan=scan,
        status=P.status_display(decision.get("status")),
        reason=P.reason_display(decision.get("reason")),
        reason_code=decision.get("reason", ""),
        fields_to_check=P.fields_to_check(decision.get("reason")),
        evidence=evidence_views,
        candidates=candidate_views,
        batch_refs=batch_refs,
        comparison_rows=_comparison_rows(scan, compare_ref),
        comparison_record=compare_ref,
        has_batch_choices=bool(_choice_context(scan)),
        used_values=used,
        # Thẻ định danh trên trang kết quả: chỉ lấy lại giá trị đã dùng để đối chiếu, không thêm số liệu.
        id_cards=[by_key[k] for k in ("batch_number", "expiry_date")],
        detail_cards=[by_key[k] for k in ("manufacture_date", "package_size")],
        product_title=by_key["product_name"]["value"],
        unclear_label="Chưa rõ" if scan.origin == "ocr" else "Không nhập",
        scope_label=_scope_label(scan),
        **_scope_context(scan),
        **extra,
        disclaimer=P.disclaimer(scan.snapshot),
        snapshot_label=P.format_date(scan.snapshot),
    )
    return render(request, "scanner/result.html", ctx, status=status)


# --------------------------------------------------------------------------- Tra cứu thủ công


@require_http_methods(["GET", "POST"])
def manual(request):
    form = ManualLookupForm(request.POST) if request.method == "POST" else ManualLookupForm()
    ctx = _base_context("lookup", form=form, rows=_field_rows(form, {}), product_names=services.product_names())
    if request.method == "POST":
        if form.is_valid():
            try:
                scan = services.manual_lookup(form.corrections(), form.confirmations())
            except EngineError as exc:
                return render(request, "scanner/manual.html", {**ctx, **_error_context(exc)}, status=_error_http(exc))
            services.save_scan(_session(request), scan)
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
    except EngineError as exc:
        return render(request, "scanner/recall_list.html", {**ctx, **_error_context(exc)}, status=_error_http(exc))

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
        snapshot_label=P.format_date(services.catalog_snapshot()),
    )
    return render(request, "scanner/recall_list.html", ctx)


@require_GET
def recall_detail(request, record_id: str):
    try:
        record = services.find_recall(record_id)
        if record is None:
            raise Http404("Không có hồ sơ.")
        related = services.related_recalls(record)
    except EngineError as exc:
        return render(request, "scanner/recall_detail.html", {**_base_context("recalls"), **_error_context(exc)},
                      status=_error_http(exc))
    view = P.record_row(record)
    return render(request, "scanner/recall_detail.html", _base_context(
        "recalls",
        record=view,
        detail_rows=[(label, value) for label, value in P.record_detail(record) if value],
        same_name=[P.record_row(r) for r in related["same_name"]],
        same_batch=[P.record_row(r) for r in related["same_batch"]],
        review_note=P.REVIEW_NOTE,
        snapshot_label=P.format_date(services.catalog_snapshot()),
    ))
