/* Trang xác minh và tra cứu thủ công.
 * 1) Nút lịch cạnh ô NSX/HSD: <input type="date"> trong suốt (không có name) mở lịch của trình duyệt;
 *    chọn xong thì ghi dd/mm/yyyy vào ô chữ. Ô chữ là ô duy nhất được gửi; server đổi sang ISO cho engine.
 *    Nếu ô chữ đang có ngày hợp lệ thì lịch mở đúng ngày đó. Không tick ô xác nhận nào.
 * 2) Chọn khung/dòng OCR để điền vào ô; ẩn/hiện khung (chỉ khi có ảnh OCR).
 * Điền giá trị KHÔNG tự tick xác nhận; nếu ô xác nhận đang tick thì bỏ tick vì giá trị đã đổi.
 * Chạm (click) là đủ, không dựa vào hover.
 */
(function () {
  "use strict";
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };

  // Chuỗi trong ô chữ -> "yyyy-mm-dd" nếu là ngày hợp lệ (cùng các dạng server nhận), ngược lại "".
  function toIso(text) {
    var s = (text || "").trim(), d, m, y, r;
    if ((r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s))) { y = +r[1]; m = +r[2]; d = +r[3]; }
    else if ((r = /^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4}|\d{2})$/.exec(s))) {
      d = +r[1]; m = +r[2]; y = +r[3];
      if (r[3].length === 2) y += y < 69 ? 2000 : 1900;  // như %y của Python
    }
    else if ((r = /^(\d{2})(\d{2})(\d{4})$/.exec(s))) { d = +r[1]; m = +r[2]; y = +r[3]; }
    else return "";
    var dt = new Date(Date.UTC(y, m - 1, d));
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== m - 1 || dt.getUTCDate() !== d) return "";
    return y + "-" + pad(m) + "-" + pad(d);
  }

  document.querySelectorAll("[data-date-picker]").forEach(function (wrap) {
    var picker = wrap.querySelector('input[data-date-for]');
    var text = picker && document.getElementById(picker.getAttribute("data-date-for"));
    if (!text || picker.type !== "date") return;  // trình duyệt không hỗ trợ type="date": giữ nút ẩn
    wrap.hidden = false;

    function sync() { picker.value = toIso(text.value); }
    sync();
    text.addEventListener("input", sync);
    picker.addEventListener("focus", sync);
    picker.addEventListener("click", function () {
      sync();
      if (typeof picker.showPicker === "function") {
        try { picker.showPicker(); } catch (e) { /* trình duyệt tự mở lịch khi chạm */ }
      }
    });
    picker.addEventListener("change", function () {
      var r = /^(\d{4})-(\d{2})-(\d{2})$/.exec(picker.value);
      if (!r) return;
      text.value = r[3] + "/" + r[2] + "/" + r[1];
      text.dispatchEvent(new Event("input", { bubbles: true }));
      text.dispatchEvent(new Event("change", { bubbles: true }));
    });
  });
})();

(function () {
  "use strict";
  var view = document.querySelector("[data-ocr-view]");
  if (!view) return;

  function readJson(id) {
    var el = document.getElementById(id);
    try { return el ? JSON.parse(el.textContent) : {}; } catch (e) { return {}; }
  }
  var fills = readJson("rl-line-fill");
  var picker = view.querySelector("[data-line-picker]");
  var pickerText = picker.querySelector("[data-picker-text]");
  var pickerMsg = picker.querySelector("[data-picker-msg]");
  var toggle = view.querySelector("[data-toggle-boxes]");
  var current = null;

  function select(index) {
    current = String(index);
    view.querySelectorAll(".is-selected").forEach(function (el) { el.classList.remove("is-selected"); });
    view.querySelectorAll('[data-line="' + current + '"]').forEach(function (el) { el.classList.add("is-selected"); });
    var btn = view.querySelector('button[data-line="' + current + '"] .rl-ocr-line__text');
    pickerText.textContent = btn ? btn.textContent : "";
    pickerMsg.textContent = "";
    var values = fills[current] || {};
    picker.querySelectorAll("[data-pick]").forEach(function (b) {
      var ok = !!values[b.getAttribute("data-pick")];
      b.disabled = !ok;
      b.title = ok ? "" : "Không lấy được giá trị phù hợp từ dòng này";
    });
    picker.hidden = false;
    var first = picker.querySelector("[data-pick]:not([disabled])");
    (first || picker.querySelector("[data-pick-cancel]")).focus({ preventScroll: true });
  }

  function close() {
    picker.hidden = true;
    view.querySelectorAll(".is-selected").forEach(function (el) { el.classList.remove("is-selected"); });
    current = null;
  }

  view.addEventListener("click", function (event) {
    var lineEl = event.target.closest("[data-line]");
    if (lineEl && view.contains(lineEl)) {
      event.preventDefault();
      select(lineEl.getAttribute("data-line"));
      return;
    }
    var pick = event.target.closest("[data-pick]");
    if (pick && current !== null) {
      var field = pick.getAttribute("data-pick");
      var value = (fills[current] || {})[field] || "";
      var input = document.getElementById("id_" + field);
      if (!input || !value) {
        pickerMsg.textContent = "Không điền được: hãy nhập tay.";
        return;
      }
      window.RecallLens.fillField(input, value, "id_confirm_" + field);
      close();
      return;
    }
    if (event.target.closest("[data-pick-cancel]")) close();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !picker.hidden) close();
  });

  toggle.addEventListener("click", function () {
    var hidden = view.classList.toggle("rl-boxes-hidden");
    toggle.setAttribute("aria-pressed", hidden ? "false" : "true");
    toggle.textContent = hidden ? "Hiện khung" : "Ẩn khung";
  });

  var zoomDialog = document.querySelector("[data-zoom-dialog]");
  var zoomImg = zoomDialog ? zoomDialog.querySelector("[data-zoom-img]") : null;
  var zoomTitle = zoomDialog ? zoomDialog.querySelector("[data-zoom-title]") : null;
  var zoomClose = zoomDialog ? zoomDialog.querySelector("[data-zoom-close]") : null;

  function closeZoom() {
    if (!zoomDialog) return;
    zoomDialog.hidden = true;
    if (zoomImg) zoomImg.src = "";
  }

  if (zoomDialog && zoomImg) {
    view.addEventListener("click", function (event) {
      var btn = event.target.closest("[data-zoom-src]");
      if (!btn) return;
      zoomImg.src = btn.getAttribute("data-zoom-src") || "";
      if (zoomTitle) zoomTitle.textContent = btn.getAttribute("data-zoom-label") || "Ảnh bao bì";
      zoomDialog.hidden = false;
      if (zoomClose) zoomClose.focus({ preventScroll: true });
    });
    if (zoomClose) zoomClose.addEventListener("click", closeZoom);
    zoomDialog.addEventListener("click", function (event) {
      if (event.target === zoomDialog) closeZoom();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !zoomDialog.hidden) closeZoom();
    });
  }
})();
