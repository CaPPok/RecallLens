/* Trang tải ảnh: gom ảnh từ camera + thư viện vào một danh sách, xem trước, xóa từng ảnh.
 * Không có JS (hoặc trình duyệt không hỗ trợ DataTransfer): 2 input gốc vẫn gửi trực tiếp,
 * server luôn kiểm tra lại số lượng/kích thước/loại file.
 */
(function () {
  "use strict";
  var form = document.querySelector("form[data-upload]");
  if (!form) return;

  try { new DataTransfer(); } catch (e) { return; }

  var maxFiles = parseInt(form.getAttribute("data-max-files"), 10) || 4;
  var maxBytes = parseInt(form.getAttribute("data-max-bytes"), 10) || 10 * 1024 * 1024;
  var pickers = form.querySelectorAll("input[data-picker]");
  var target = form.querySelector("input[data-upload-target]");
  var preview = form.querySelector("[data-preview]");
  var status = form.querySelector("[data-upload-status]");
  var submit = form.querySelector('button[type="submit"]')
    || (form.id ? document.querySelector('button[type="submit"][form="' + form.id + '"]') : null);
  var files = [];
  var urls = [];

  pickers.forEach(function (p) { p.removeAttribute("name"); });
  target.setAttribute("name", "images");

  function say(msg, isError) {
    status.textContent = msg || "";
    status.classList.toggle("text-danger", !!isError);
  }

  function sync() {
    var dt = new DataTransfer();
    files.forEach(function (f) { dt.items.add(f); });
    target.files = dt.files;
    if (submit) submit.disabled = files.length === 0;
    form.querySelectorAll("[data-count]").forEach(function (el) { el.textContent = String(files.length); });
  }

  function render() {
    urls.forEach(function (u) { URL.revokeObjectURL(u); });
    urls = [];
    preview.innerHTML = "";
    files.forEach(function (f, i) {
      var url = URL.createObjectURL(f);
      urls.push(url);
      var li = document.createElement("li");
      li.className = "rl-preview__item";
      var img = document.createElement("img");
      img.src = url;
      img.alt = "Ảnh " + (i + 1) + " đã chọn";
      var meta = document.createElement("span");
      meta.className = "rl-preview__meta";
      meta.textContent = (i + 1) + ". " + (f.size >= 1048576
        ? (f.size / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(f.size / 1024)) + " KB");
      var rm = document.createElement("button");
      rm.type = "button";
      rm.className = "rl-preview__remove";
      rm.setAttribute("aria-label", "Xóa ảnh " + (i + 1));
      rm.textContent = "×";
      rm.addEventListener("click", function () {
        files.splice(i, 1);
        render();
        sync();
        say("Đã xóa ảnh " + (i + 1) + ".");
      });
      li.append(img, meta, rm);
      preview.appendChild(li);
    });
  }

  function add(list) {
    var errors = [];
    Array.prototype.forEach.call(list, function (f) {
      if (files.length >= maxFiles) {
        errors.push("Chỉ được chọn tối đa " + maxFiles + " ảnh.");
      } else if (f.type && !/^image\//.test(f.type)) {
        errors.push("«" + f.name + "» không phải ảnh.");
      } else if (/heic|heif/i.test(f.type)) {
        errors.push("«" + f.name + "» là ảnh HEIC chưa hỗ trợ; hãy chụp ở định dạng JPEG.");
      } else if (f.size > maxBytes) {
        errors.push("«" + f.name + "» lớn hơn " + Math.round(maxBytes / 1048576) + " MB.");
      } else {
        files.push(f);
      }
    });
    render();
    sync();
    say(errors.length ? Array.from(new Set(errors)).join(" ") : "Đã chọn " + files.length + "/" + maxFiles + " ảnh.",
        errors.length > 0);
  }

  pickers.forEach(function (p) {
    p.addEventListener("change", function () {
      add(p.files);
      p.value = "";
    });
  });

  form.addEventListener("submit", function (event) {
    if (files.length === 0) {
      event.preventDefault();
      say("Hãy chụp hoặc chọn ít nhất 1 ảnh.", true);
    }
  });

  sync();
})();
