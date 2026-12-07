"""RecallGuard - Web Demo (Streamlit).

Chạy: streamlit run app/streamlit_app.py

File này chỉ lo giao diện. Mọi xử lý đi qua ``recallguard.api``; khi TV2/TV3 thêm
``ocr.py``/``matching.py`` theo ``contracts.py``, app tự dùng bản thật.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from recallguard import api  # noqa: E402

NOT_SAFE = "Không tìm thấy trong cơ sở dữ liệu không có nghĩa là sản phẩm an toàn."
METHOD_LABELS = {
    "M0": "M0 · Theo tên (baseline)",
    "M1": "M1 · Tên + số lô chính xác",
    "M2": "M2 · Chuẩn hóa + xác minh",
}
STATUS_UI = {
    "MATCHED": (st.error, "TRÙNG HỒ SƠ THU HỒI"),
    "NOT_MATCHED": (st.success, "Chưa tìm thấy trong dữ liệu hiện có"),
    "UNCERTAIN": (st.warning, "Chưa đủ căn cứ kết luận, cần xác minh"),
}
SOURCE_LABELS = {"OCR": "OCR", "USER_INPUT": "nhập tay", "USER_CONFIRMED": "người dùng xác nhận"}
FIELD_LABELS = {
    "product_name": "Tên sản phẩm",
    "lot": "Số lô",
    "mfg_date": "NSX",
    "exp_date": "HSD",
    "pack_size": "Quy cách",
}
RECORD_COLS = [
    "product_name", "batch_number", "package_size", "manufacture_date", "expiry_date",
    "recall_scope", "document_number", "issuing_authority", "notice_date",
    "status_as_of_snapshot", "quality_flag", "matching_eligible", "source_url",
]
LINK_COL = {"source_url": st.column_config.LinkColumn("Nguồn", display_text="Mở nguồn")}

st.set_page_config(page_title="RecallGuard", layout="wide")


# --------------------------------------------------------------------------- Cache


@st.cache_resource(show_spinner="Đang nạp mô hình OCR...")
def ocr_engine():
    return api.load_ocr_engine()


@st.cache_data(show_spinner=False, max_entries=64)
def prepared_image(data: bytes, preprocess: bool):
    img = api.decode_image(data)
    return api.preprocess_image(img) if preprocess else img


@st.cache_data(show_spinner=False, max_entries=64)
def ocr_image(data: bytes, preprocess: bool):
    return api.run_ocr(prepared_image(data, preprocess), ocr_engine())


@st.cache_data(show_spinner="Đang đọc kho thu hồi...")
def recalls() -> pd.DataFrame:
    return api.load_recalls()


# --------------------------------------------------------------------------- Hiển thị


def md_link(text: str, url: str) -> str:
    return f"[{text}](<{url}>)" if url else text


def show_result(res: api.MatchResult, compact: bool = False) -> None:
    box, label = STATUS_UI[res.status]
    lines = [f"**{label}** · {METHOD_LABELS[res.method]}", ""]
    lines += [f"- {r}" for r in res.reasons]
    if res.status == "NOT_MATCHED":
        lines += ["", f"**{NOT_SAFE}**"]
    box("\n".join(lines))

    if res.matched_records:
        title = "Hồ sơ trùng" if res.status == "MATCHED" else "Hồ sơ ứng viên cần xác minh"
        with st.expander(f"{title} ({len(res.matched_records)})", expanded=not compact):
            st.dataframe(
                pd.DataFrame(res.matched_records)[RECORD_COLS],
                column_config=LINK_COL, hide_index=True, width="stretch",
            )
    if res.sources and not compact:
        st.markdown("**Nguồn đối chiếu**")
        st.markdown("\n".join(f"- {md_link(s.source_locator or s.source_url, s.source_url)}" for s in res.sources))


def show_scope_alerts(scope_matches: list[dict[str, str]]) -> None:
    for r in scope_matches:
        doc = f"{r['document_number']} ({r['issuing_authority']}), công bố {r['notice_date'] or r['notice_month']}"
        src = md_link("Xem văn bản nguồn", r["source_url"])
        if r["recall_scope"] == "ALL_BATCHES":
            st.error(
                f"**Toàn bộ sản phẩm bị thu hồi:** {r['product_name']}, áp dụng bất kể số lô.\n\n"
                f"Theo {doc}. Phạm vi: {r['geographic_scope'] or 'không nêu'}. "
                f"Đơn vị: {r['responsible_company'] or 'không nêu'}. {src}"
            )
        else:
            cond = ", ".join(
                f"{lbl} {r[col]}"
                for lbl, col in (("quy cách", "package_size"), ("NSX", "manufacture_date"), ("HSD", "expiry_date"))
                if r[col]
            ) or "xem văn bản nguồn"
            st.warning(
                f"**Thu hồi có điều kiện:** {r['product_name']}.\n\n"
                f"Điều kiện: {cond}. {r['verification_note']}\n\nTheo {doc}. {src}"
            )


def show_field_sources(ext: api.Extraction) -> None:
    if ext.field_sources:
        parts = [f"{FIELD_LABELS[k]}: {SOURCE_LABELS.get(v, v)}" for k, v in ext.field_sources.items()]
        st.caption("Nguồn giá trị dùng để đối sánh: " + " · ".join(parts))


def run_and_show(ext: api.Extraction, methods: list[str], df: pd.DataFrame) -> None:
    results = [api.match(m, ext, df) for m in methods]
    show_scope_alerts(results[0].scope_matches)
    if len(results) == 1:
        show_result(results[0])
    else:
        for col, res in zip(st.columns(len(results)), results):
            with col:
                show_result(res, compact=True)
        st.markdown("**Nguồn đối chiếu**")
        sources = {(s.source_url, s.source_locator) for r in results for s in r.sources}
        st.markdown("\n".join(f"- {md_link(loc or url, url)}" for url, loc in sorted(sources)) or "_Không có_")


# --------------------------------------------------------------------------- Bố cục

with st.sidebar:
    st.header("Thiết lập")
    method = st.radio("Phương án đối sánh", api.METHODS, index=2, format_func=METHOD_LABELS.get)
    preprocess = st.toggle("Tiền xử lý ảnh", value=True)
    compare_all = st.toggle("So sánh cả 3 phương án", value=False)
    if method == "M0" and not compare_all:
        st.caption("M0 là baseline nghiên cứu, không dùng để khẳng định lô.")
    st.divider()
    st.caption(f"Dữ liệu snapshot {api.SNAPSHOT_DATE}. Không phải cảnh báo thu hồi thời gian thực.")

st.title("RecallGuard")
st.caption("Kiểm tra thực phẩm đóng gói có thuộc lô bị thu hồi tại Việt Nam qua ảnh bao bì")

if api.IS_STUB:
    st.warning(
        f"**Đang chạy bản tạm** ({', '.join(api.STUB_PARTS)}). OCR chưa đọc ảnh; hãy nhập tên và số lô ở form. "
        "Đối sánh chỉ khớp chuỗi chính xác. Kết quả chỉ để thử giao diện, không phải kết quả thực nghiệm."
    )

with st.expander("Giới thiệu, hướng dẫn chụp ảnh và giới hạn dữ liệu"):
    st.markdown(
        f"""
**Mục đích.** Đối chiếu tên sản phẩm, số lô, NSX/HSD, quy cách trên bao bì với các hồ sơ thu hồi
chính thức tại Việt Nam đã được nhóm thu thập.

**Cách chụp.** Chụp rõ mặt có **tên sản phẩm và quy cách**, và vùng in **LOT/BATCH, NSX/HSD**
(thường ở đáy lon, nắp, mép túi). Có thể tải nhiều ảnh của **cùng một sản phẩm**.
Tránh lóa sáng, giữ chữ nằm ngang.

**Giới hạn.**
- Dữ liệu thu thập chọn lọc từ 2024 đến {api.SNAPSHOT_DATE}, không phải danh mục đầy đủ hay thời gian thực.
- Kết quả là tra cứu hồ sơ lịch sử, không chứng nhận an toàn và không cho biết chương trình thu hồi còn mở hay không.
- Ảnh chỉ được xử lý trong phiên làm việc, không được lưu lại.
"""
    )

tab_check, tab_db, tab_eval = st.tabs(["Kiểm tra", "Cơ sở dữ liệu thu hồi", "Đánh giá"])

# --------------------------------------------------------------------------- Tab Kiểm tra

with tab_check:
    df_all = recalls()
    uploads = st.file_uploader(
        "Tải ảnh bao bì (JPEG/PNG), có thể chọn nhiều ảnh của cùng sản phẩm",
        type=["jpg", "jpeg", "png"], accept_multiple_files=True,
    )
    images = [(f.name, f.getvalue()) for f in uploads or []]
    if st.toggle("Chụp bằng camera"):
        shot = st.camera_input("Chụp ảnh bao bì")
        if shot is not None:
            images.append(("camera.jpg", shot.getvalue()))

    ocr_lists, shown = [], []
    with st.spinner("Đang OCR..."):
        for name, data in images:
            try:
                ocr_lists.append(ocr_image(data, preprocess))
                shown.append((name, data))
            except ValueError as exc:
                st.error(f"{name}: {exc}")

    if shown:
        cols = st.columns(min(len(shown), 3))
        for i, (name, data) in enumerate(shown):
            with cols[i % len(cols)]:
                st.image(data, caption=name)
                if preprocess:
                    with st.expander("Ảnh sau tiền xử lý"):
                        st.image(prepared_image(data, True))

    ocr_ext = api.extract(api.merge_ocr(ocr_lists))
    if shown:
        with st.expander("Văn bản OCR gốc"):
            if ocr_ext.raw_text.strip():
                st.code(ocr_ext.raw_text, language=None)
                st.dataframe(
                    pd.DataFrame([{"text": r.text, "confidence": r.confidence} for r in api.merge_ocr(ocr_lists)]),
                    hide_index=True, width="stretch",
                )
            else:
                st.info("OCR chưa đọc được chữ nào. Hãy chụp lại rõ hơn hoặc nhập tay ở form bên dưới.")

    # Form reset khi bộ ảnh hoặc chế độ tiền xử lý thay đổi.
    sig = hashlib.sha1(b"".join(d for _, d in shown) + (bytes([preprocess]) if shown else b"")).hexdigest()[:12]
    ocr_lot = ocr_ext.lot_candidates[0].value if ocr_ext.lot_candidates else ""
    tag = lambda v: " (OCR)" if v else ""  # noqa: E731

    st.subheader("Xác minh và bổ sung thông tin")
    with st.form(f"verify_{sig}"):
        c1, c2 = st.columns(2)
        edits = {
            "product_name": c1.text_input("Tên sản phẩm" + tag(ocr_ext.product_name), ocr_ext.product_name or ""),
            "lot": c2.text_input("Số lô (LOT/BATCH)" + tag(ocr_lot), ocr_lot,
                                 help="Nhập đúng như in trên bao bì, kể cả số 0 ở đầu và dấu chấm/gạch."),
            "mfg_date": c1.text_input("NSX" + tag(ocr_ext.mfg_date), ocr_ext.mfg_date or "",
                                      placeholder="YYYY-MM-DD hoặc như in trên bao bì"),
            "exp_date": c2.text_input("HSD" + tag(ocr_ext.exp_date), ocr_ext.exp_date or "",
                                      placeholder="YYYY-MM-DD hoặc như in trên bao bì"),
            "pack_size": c1.text_input("Quy cách" + tag(ocr_ext.pack_size), ocr_ext.pack_size or "",
                                       placeholder="vd. 400g, 30 viên/hộp"),
        }
        if len(ocr_ext.lot_candidates) > 1:
            st.caption("Ứng viên số lô từ OCR: " + ", ".join(c.value for c in ocr_ext.lot_candidates))
        submitted = st.form_submit_button("Kiểm tra lại", type="primary")

    saved = st.session_state.setdefault("edits", {})
    if submitted:
        saved[sig] = edits

    methods = list(api.METHODS) if compare_all else [method]
    if sig in saved:
        final_ext = api.apply_user_edits(ocr_ext, saved[sig])
        st.subheader("Kết quả")
        show_field_sources(final_ext)
        run_and_show(final_ext, methods, df_all)
        if shown:
            with st.expander("Kết quả chỉ dùng OCR, trước khi bổ sung (so sánh E4)"):
                run_and_show(ocr_ext, methods, df_all)
    elif shown:
        st.subheader("Kết quả từ OCR")
        show_field_sources(ocr_ext)
        run_and_show(ocr_ext, methods, df_all)
        st.caption("Sửa hoặc bổ sung thông tin ở form rồi bấm **Kiểm tra lại**.")
    else:
        st.info("Tải ảnh bao bì, hoặc nhập trực tiếp tên sản phẩm và số lô rồi bấm **Kiểm tra lại**.")

# --------------------------------------------------------------------------- Tab Cơ sở dữ liệu

with tab_db:
    df_all = recalls()
    main = df_all[df_all["source_table"] == "recalls"]
    sup = df_all[df_all["source_table"] == "bo_sung"]
    s_main, s_sup = api.recall_summary(main), api.recall_summary(sup)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Số hồ sơ thu hồi", api.recall_summary(df_all)["records"])
    m2.metric("Dòng thu hồi theo lô", s_main["rows"])
    m3.metric("Dòng đủ điều kiện matching", s_main["eligible"])
    m4.metric("Dòng bổ sung (toàn bộ/điều kiện)", s_sup["rows"])
    st.caption(f"Snapshot {api.SNAPSHOT_DATE}. Ô trống là nguồn không công bố, không được tự điền.")

    table = st.radio(
        "Bảng", ["Theo lô", "Bổ sung", "Tất cả"], horizontal=True,
        captions=[f"{len(main)} dòng", f"{len(sup)} dòng", f"{len(df_all)} dòng"],
    )
    base = {"Theo lô": main, "Bổ sung": sup, "Tất cả": df_all}[table]

    query = st.text_input("Tìm kiếm", placeholder="Tên sản phẩm, số lô, doanh nghiệp, số văn bản...")
    f1, f2, f3 = st.columns(3)
    scopes = f1.multiselect("Phạm vi thu hồi", sorted(base["recall_scope"].unique()))
    flags = f2.multiselect("Quality flag", sorted(base["quality_flag"].unique()))
    cats = f3.multiselect("Nhóm sản phẩm", sorted(v for v in base["product_category"].unique() if v))

    filtered = api.filter_recalls(base, query, scopes, flags, cats)
    show_all = st.toggle("Hiện tất cả cột")
    st.caption(f"{len(filtered)} / {len(base)} dòng")
    st.dataframe(
        filtered if show_all else filtered[["record_id", "recall_id", *RECORD_COLS]],
        column_config=LINK_COL, hide_index=True, width="stretch",
    )

# --------------------------------------------------------------------------- Tab Đánh giá

with tab_eval:
    arts = api.list_evaluation_artifacts()
    if not arts["metrics"] and not arts["figures"]:
        st.info(
            "Chưa có kết quả đánh giá thực chạy.\n\n"
            "TV2/TV3 xuất kết quả vào `artifacts/metrics/` (`.csv`, `.json`, `.md`, `.txt`) "
            "và biểu đồ vào `artifacts/figures/` (`.png`, `.jpg`, `.svg`); tab này tự hiển thị.\n\n"
            "Mỗi file nên ghi rõ: thực nghiệm (E1–E4), phương án (M0/M1/M2), snapshot dữ liệu, "
            "số mẫu, loại mẫu thật/tổng hợp. Không đưa số liệu giả vào demo."
        )
    for path in arts["metrics"]:
        st.markdown(f"**{path.name}**")
        suffix = path.suffix.lower()
        if suffix == ".csv":
            st.dataframe(pd.read_csv(path, dtype=str, keep_default_na=False), hide_index=True, width="stretch")
        elif suffix == ".json":
            st.json(json.loads(path.read_text(encoding="utf-8")))
        elif suffix == ".md":
            st.markdown(path.read_text(encoding="utf-8"))
        else:
            st.text(path.read_text(encoding="utf-8"))
    if arts["figures"]:
        cols = st.columns(2)
        for i, path in enumerate(arts["figures"]):
            with cols[i % 2]:
                st.image(str(path), caption=path.name)
