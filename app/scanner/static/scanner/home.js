/* Trang chủ: kéo thả ảnh vào thẻ hero (laptop). Không có JS hoặc trình duyệt thiếu DataTransfer thì
 * hai nút "Chụp ảnh OCR" / "Tải ảnh lên" vẫn hoạt động. Server luôn kiểm tra lại loại file, số lượng, kích thước.
 */
(function () {
  "use strict";
  var hero = document.querySelector("[data-hero-drop]");
  var form = document.querySelector("form[data-home-scan]");
  var input = document.getElementById("rl-home-upload");
  if (!hero || !form || !input) return;

  function hasFiles(e) {
    return e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], "Files") !== -1;
  }

  ["dragenter", "dragover"].forEach(function (type) {
    hero.addEventListener(type, function (e) {
      if (!hasFiles(e)) return;
      e.preventDefault();
      hero.classList.add("is-dragover");
    });
  });
  hero.addEventListener("dragleave", function (e) {
    if (e.relatedTarget && hero.contains(e.relatedTarget)) return;
    hero.classList.remove("is-dragover");
  });
  hero.addEventListener("drop", function (e) {
    hero.classList.remove("is-dragover");
    if (!hasFiles(e) || !e.dataTransfer.files.length) return;
    e.preventDefault();
    input.files = e.dataTransfer.files;
    form.submit();
  });
})();
