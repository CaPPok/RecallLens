/* RecallLens - JS dùng chung (thuần, không phụ thuộc thư viện).
 *
 * 1) <form data-busy>: khi submit, khóa nút gửi và đặt aria-busy="true" (CSS hiện .rl-busy-indicator).
 * 2) <button data-fill-target="id" data-fill-value="..." [data-confirm-target="id"]>: điền giá trị
 *    vào ô input. KHÔNG tự tick xác nhận: nếu ô xác nhận đang tick thì bỏ tick (giá trị đã đổi),
 *    rồi cuộn tới ô xác nhận để người dùng tự kiểm tra và tick.
 * 3) <button data-focus-target="id" [data-confirm-target="id"]>: đưa con trỏ vào ô để nhập tay.
 * 4) Ô tick «Xác nhận thông tin» [data-action-confirm]: bỏ tick khi tên sản phẩm hoặc số lô đổi (xác nhận gắn với
 *    giá trị đã xem) và khi quay lại trang bằng nút Back (trình duyệt có thể giữ trạng thái tick cũ).
 */
(function () {
  "use strict";

  function markBusy(form) {
    form.setAttribute("aria-busy", "true");
    form.querySelectorAll('button[type="submit"], input[type="submit"]').forEach(function (b) {
      b.disabled = true;
    });
  }

  function resetBusy() {
    document.querySelectorAll('form[aria-busy="true"]').forEach(function (form) {
      form.removeAttribute("aria-busy");
      form.querySelectorAll('button[type="submit"], input[type="submit"]').forEach(function (b) {
        b.disabled = false;
      });
    });
  }

  function flash(el) {
    var box = el.closest(".rl-field") || el;
    box.classList.remove("rl-just-filled");
    void box.offsetWidth;
    box.classList.add("rl-just-filled");
  }

  function untick(confirmId) {
    var confirm = confirmId && document.getElementById(confirmId);
    if (confirm && confirm.checked) {
      confirm.checked = false;
      confirm.dispatchEvent(new Event("change", { bubbles: true }));
    }
    return confirm;
  }

  function reveal(target, focusEl) {
    var smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "center" });
    focusEl.focus({ preventScroll: true });
  }

  /** Điền giá trị vào ô; không tự tick, không tự gửi form. */
  function fillField(input, value, confirmId) {
    input.value = value;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    var confirm = untick(confirmId);
    flash(input);
    reveal(confirm ? (confirm.closest(".rl-confirm") || confirm) : input, confirm || input);
  }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-busy")) return;
    if (event.defaultPrevented) return;
    // Cho phép trình duyệt gửi form trước khi khóa nút (giữ giá trị của nút submit).
    window.setTimeout(function () { markBusy(form); }, 0);
  });

  // Quay lại bằng nút Back (bfcache): mở khóa form.
  window.addEventListener("pageshow", resetBusy);

  function untickConfirm(scope) {
    (scope || document).querySelectorAll("input[data-action-confirm]").forEach(function (box) { box.checked = false; });
  }
  // Back/Forward có thể khôi phục ô đã tick: luôn bắt người dùng tick lại.
  window.addEventListener("pageshow", function () { untickConfirm(document); });
  document.addEventListener("input", function (event) {
    var el = event.target;
    if (el.form && (el.name === "product_name" || el.name === "batch_number")) untickConfirm(el.form);
  });

  document.addEventListener("click", function (event) {
    var fillBtn = event.target.closest("[data-fill-target]");
    if (fillBtn) {
      event.preventDefault();
      var input = document.getElementById(fillBtn.getAttribute("data-fill-target"));
      if (input) fillField(input, fillBtn.getAttribute("data-fill-value") || "", fillBtn.getAttribute("data-confirm-target"));
      return;
    }
    var focusBtn = event.target.closest("[data-focus-target]");
    if (focusBtn) {
      event.preventDefault();
      var el = document.getElementById(focusBtn.getAttribute("data-focus-target"));
      if (!el) return;
      untick(focusBtn.getAttribute("data-confirm-target"));
      reveal(el, el);
      if (el.select) el.select();
    }
  });

  window.RecallLens = window.RecallLens || {};
  window.RecallLens.markBusy = markBusy;
  window.RecallLens.fillField = fillField;
})();
