"""Views của scanner. Không import ``src``; mọi truy cập engine/dữ liệu qua ``services``."""

from __future__ import annotations

from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from . import presentation as P
from . import services
from .forms import MAX_FILE_BYTES, MAX_FILES, ManualLookupForm, UploadForm, VerificationForm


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


# --------------------------------------------------------------------------- Upload


@require_http_methods(["GET", "POST"])
def upload(request):
    form = UploadForm(request.POST, request.FILES) if request.method == "POST" else UploadForm()
    ctx = _base_context("scan", form=form, max_files=MAX_FILES, max_bytes=MAX_FILE_BYTES,
                        max_mb=MAX_FILE_BYTES // (1024 * 1024))
    if request.method == "POST":
        try:
            if form.is_valid():
                try:
                    scan = services.analyze_upload(form.cleaned_data["images"])
                except services.ScannerServiceError as exc:
                    return render(request, "scanner/upload.html", {**ctx, **_error_context(exc)},
                                  status=exc.http_status)
                return redirect("scanner:verify", scan_id=scan.id)
        finally:
            _close_uploads(request)
        return render(request, "scanner/upload.html", ctx, status=400)
    return render(request, "scanner/upload.html", ctx)


# --------------------------------------------------------------------------- Xác minh


def _field_rows(form: VerificationForm, fields: dict) -> list[dict]:
    rows = []
    for k in services.FIELDS:
        f = fields.get(k) or {}
        state_label, state_tone = P.field_state(f.get("state", "MISSING"))
        suggestions = list(f.get("suggestions") or []) + [c["value"] for c in f.get("candidates") or []
                                                          if f.get("state") == "AMBIGUOUS"]
        rows.append({
            "key": k,
            "field": form[k],
            "confirm": form[f"confirm_{k}"] if f"confirm_{k}" in form.fields else None,
            "state_label": state_label,
            "state_tone": state_tone,
            "has_ocr": bool(fields),
            "suggestions": list(dict.fromkeys(s for s in suggestions if s)),
            "raw": [r for r in f.get("raw") or [] if r],
        })
    return rows


@require_http_methods(["GET", "POST"])
def verify(request, scan_id: str):
    scan = services.get_scan(scan_id)
    if scan is None:
        return _expired(request)
    form_cls = ManualLookupForm if scan.origin == "manual" else VerificationForm
    kwargs = {} if scan.origin == "manual" else {"ocr_fields": scan.fields}
    ctx = _base_context("scan" if scan.origin == "ocr" else "lookup", scan=scan)

    if request.method == "POST":
        form = form_cls(request.POST, **kwargs)
        if form.is_valid():
            try:
                services.rematch(scan, form.corrections(), form.scope_verified())
            except services.ScannerServiceError as exc:
                ctx.update(_error_context(exc))
                return render(request, "scanner/verify.html",
                              {**ctx, "form": form, "rows": _field_rows(form, scan.fields)}, status=exc.http_status)
            return redirect("scanner:result", scan_id=scan.id)
        status = 400
    else:
        # Hiện lại giá trị đã sửa lần trước; các ô xác nhận luôn để trống.
        initial = {k: scan.corrections.get(k, form_cls(**kwargs).ocr_values[k]) for k in services.FIELDS}
        form = form_cls(initial=initial, **kwargs)
        status = 200
    return render(request, "scanner/verify.html",
                  {**ctx, "form": form, "rows": _field_rows(form, scan.fields)}, status=status)


# --------------------------------------------------------------------------- Kết quả


def _used_values(scan: services.Scan) -> list[dict]:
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


def result(request, scan_id: str):
    scan = services.get_scan(scan_id)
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
            return redirect("scanner:result", scan_id=scan.id)
        return render(request, "scanner/manual.html", ctx, status=400)
    return render(request, "scanner/manual.html", ctx)
