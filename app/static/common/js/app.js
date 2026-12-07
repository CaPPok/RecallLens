/* RecallLens - JS dùng chung (thuần, không phụ thuộc thư viện).
 *
 * 1) <form data-busy>: khi submit, khóa nút gửi và đặt aria-busy="true" (CSS hiện .rl-busy-indicator).
 * 2) <button data-fill-target="id" data-fill-value="...">: điền giá trị gợi ý vào ô input,
 *    rồi đưa focus tới ô xác nhận tương ứng (data-confirm-target) để người dùng tự tick.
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

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-busy")) return;
    if (event.defaultPrevented) return;
    // Cho phép trình duyệt gửi form trước khi khóa nút (giữ giá trị của nút submit).
    window.setTimeout(function () { markBusy(form); }, 0);
  });

  // Quay lại bằng nút Back (bfcache): mở khóa form.
  window.addEventListener("pageshow", resetBusy);

  document.addEventListener("click", function (event) {
    var btn = event.target.closest("[data-fill-target]");
    if (!btn) return;
    event.preventDefault();
    var input = document.getElementById(btn.getAttribute("data-fill-target"));
    if (!input) return;
    input.value = btn.getAttribute("data-fill-value") || "";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    var confirmId = btn.getAttribute("data-confirm-target");
    var confirm = confirmId && document.getElementById(confirmId);
    (confirm || input).focus();
  });

  window.RecallLens = window.RecallLens || {};
  window.RecallLens.markBusy = markBusy;
})();
