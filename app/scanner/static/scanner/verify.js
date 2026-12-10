/* Trang xác minh: chọn khung/dòng OCR để điền vào ô; ẩn/hiện khung.
 * Điền giá trị KHÔNG tự tick xác nhận; nếu ô xác nhận đang tick thì bỏ tick vì giá trị đã đổi.
 * Chạm (click) là đủ, không dựa vào hover.
 */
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
