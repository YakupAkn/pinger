/* Pinger tanıtım sitesi — küçük etkileşimler */
(function () {
  "use strict";

  /* ---------------------------------------------------------------- menü */
  var menuBtn = document.querySelector(".menu-btn");
  var links = document.getElementById("links");
  if (menuBtn && links) {
    menuBtn.addEventListener("click", function () {
      var acik = links.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", acik ? "true" : "false");
    });
    links.addEventListener("click", function (e) {
      if (e.target.closest("a")) links.classList.remove("open");
    });
  }

  /* aktif menü bağlantısı */
  var dosya = (location.pathname.split("/").pop() || "index.html").toLowerCase();
  document.querySelectorAll(".links > a[href]").forEach(function (a) {
    var href = a.getAttribute("href");
    if (href.indexOf("#") !== -1) return;
    var hedef = href.split("#")[0];
    if (hedef && hedef.toLowerCase() === dosya) a.classList.add("active");
  });

  /* ---------------------------------------------------------------- galeri büyütme */
  var dialog = document.getElementById("buyut");
  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.id = "buyut";
    dialog.className = "foto";
    dialog.innerHTML = '<button class="kapat" aria-label="Kapat">✕</button><img alt="">';
    document.body.appendChild(dialog);
  }
  var dImg = dialog.querySelector("img");
  var dKapat = dialog.querySelector(".kapat");

  function ac(src, alt) {
    dImg.src = src;
    dImg.alt = alt || "Pinger ekran görüntüsü";
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }
  dKapat.addEventListener("click", function () { dialog.close ? dialog.close() : dialog.removeAttribute("open"); });
  dialog.addEventListener("click", function (e) {
    if (e.target === dialog) dialog.close ? dialog.close() : dialog.removeAttribute("open");
  });

  document.querySelectorAll("[data-zoom]").forEach(function (el) {
    el.setAttribute("role", "button");
    el.setAttribute("tabindex", "0");
    var img = el.querySelector("img");
    var cap = el.querySelector("b");
    el.addEventListener("click", function () { ac(el.getAttribute("data-zoom"), cap ? cap.textContent : ""); });
    el.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        ac(el.getAttribute("data-zoom"), cap ? cap.textContent : "");
      }
    });
  });

  /* ---------------------------------------------------------------- SSS arama */
  var q = document.getElementById("qa");
  if (q) {
    var bos = document.querySelector(".qa-empty");
    var sorular = Array.prototype.slice.call(document.querySelectorAll("details.q"));
    var gruplar = Array.prototype.slice.call(document.querySelectorAll(".qa-cat"));
    q.addEventListener("input", function () {
      var s = q.value.trim().toLocaleLowerCase("tr");
      var gorunen = 0;
      sorular.forEach(function (d) {
        var metin = d.textContent.toLocaleLowerCase("tr");
        var uygun = !s || metin.indexOf(s) !== -1;
        d.style.display = uygun ? "" : "none";
        if (uygun) gorunen++;
        if (s && uygun) d.setAttribute("open", "");
      });
      gruplar.forEach(function (g) {
        var var_ = g.querySelector("details.q:not([style*='none'])");
        g.style.display = var_ ? "" : "none";
      });
      if (bos) bos.classList.toggle("on", gorunen === 0);
    });
  }

  /* ---------------------------------------------------------------- sürüm bilgisi */
  var etiketler = document.querySelectorAll("[data-ver]");
  if (etiketler.length) {
    fetch("https://api.github.com/repos/YakupAkn/pinger/releases/latest", { headers: { Accept: "application/vnd.github+json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        if (!j || !j.tag_name) return;
        var v = String(j.tag_name).replace(/^v/i, "");
        etiketler.forEach(function (e) { e.textContent = "v" + v; });
      })
      .catch(function () { /* statik metin kalır */ });
  }

  /* ---------------------------------------------------------------- yıl */
  document.querySelectorAll("[data-yil]").forEach(function (e) {
    e.textContent = new Date().getFullYear();
  });
})();
