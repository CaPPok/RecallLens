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

  /* Khung chụp trong trang (laptop có webcam, hoặc điện thoại mở qua HTTPS). Ảnh chụp được đưa vào cùng
   * danh sách như ảnh chọn từ máy, nên vẫn qua đúng các kiểm tra số lượng/kích thước ở trên và ở server.
   * Trình duyệt không cho dùng camera (HTTP trong mạng LAN, từ chối quyền): giữ nút chụp gốc của máy. */
  var cam = document.querySelector("dialog[data-camera]");
  var camLabel = form.querySelector('label[for="id_camera"]');
  var library = document.getElementById("id_library");
  if (!cam || !camLabel || typeof cam.showModal !== "function" || !window.isSecureContext
      || !navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") return;

  var video = cam.querySelector("[data-camera-video]");
  var shutter = cam.querySelector("[data-camera-shutter]");
  var flash = cam.querySelector("[data-camera-flash]");
  var flashGhost = cam.querySelector("[data-camera-flash-ghost]");
  var count = cam.querySelector("[data-camera-count]");
  var stream = null;
  var torchOn = false;

  function stop() {
    if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
    stream = null;
    video.srcObject = null;
    torchOn = false;
  }

  function close() {
    stop();
    if (cam.open) cam.close();
  }

  function showCount() {
    count.textContent = files.length ? "Đã có " + files.length + "/" + maxFiles + " ảnh" : "";
  }

  function open() {
    navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } }
    }).then(function (s) {
      stream = s;
      video.srcObject = s;
      var track = s.getVideoTracks()[0];
      var caps = track && track.getCapabilities ? track.getCapabilities() : {};
      flash.hidden = !caps.torch;
      flashGhost.hidden = !!caps.torch;
      flash.setAttribute("aria-pressed", "false");
      showCount();
      cam.showModal();
      shutter.focus();
    }).catch(function () {
      say("Không mở được camera trong trình duyệt. Hãy dùng nút «Tải ảnh lên» để chọn ảnh đã chụp.", true);
    });
  }

  camLabel.addEventListener("click", function (event) {
    event.preventDefault();
    if (files.length >= maxFiles) {
      say("Chỉ được chọn tối đa " + maxFiles + " ảnh.", true);
      return;
    }
    open();
  });

  shutter.addEventListener("click", function () {
    if (!stream || !video.videoWidth) return;
    var canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    shutter.disabled = true;
    canvas.toBlob(function (blob) {
      shutter.disabled = false;
      if (!blob) return;
      add([new File([blob], "camera-" + Date.now() + ".jpg", { type: "image/jpeg" })]);
      showCount();
      if (files.length >= maxFiles) close();
    }, "image/jpeg", 0.92);
  });

  flash.addEventListener("click", function () {
    var track = stream && stream.getVideoTracks()[0];
    if (!track) return;
    torchOn = !torchOn;
    track.applyConstraints({ advanced: [{ torch: torchOn }] }).then(function () {
      flash.setAttribute("aria-pressed", String(torchOn));
    }).catch(function () { torchOn = !torchOn; });
  });

  cam.querySelectorAll("[data-camera-close]").forEach(function (b) { b.addEventListener("click", close); });
  cam.querySelector("[data-camera-gallery]").addEventListener("click", function () {
    close();
    if (library) library.click();
  });
  cam.addEventListener("close", stop);
})();
