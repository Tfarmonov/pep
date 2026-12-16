// pep: progressive enhancement only. Every feature still works with JavaScript off.
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  // Mobile navigation toggle.
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      nav.classList.toggle("is-open", !open);
    });
  }

  // Registration: note that free email domains slow verification (the server flags them too).
  var FREE = ["gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "aol.com",
              "icloud.com", "me.com", "proton.me", "protonmail.com", "gmx.com", "mail.com", "yandex.com", "zoho.com"];
  document.querySelectorAll("[data-free-email-check]").forEach(function (input) {
    var note = document.getElementById("free-email-note");
    if (!note) return;
    var check = function () {
      var domain = (input.value.split("@")[1] || "").trim().toLowerCase();
      note.hidden = FREE.indexOf(domain) === -1;
    };
    input.addEventListener("input", check);
    check();
  });

  // Submit a form when a field changes (cart quantities).
  document.querySelectorAll("[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () {
      if (el.form && el.checkValidity()) el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit();
    });
  });

  // Ask before consequential admin actions.
  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    el.addEventListener("click", function (e) {
      if (!window.confirm(el.getAttribute("data-confirm"))) e.preventDefault();
    });
  });

  // A checkbox enables a submit button (the server re-checks the attestation regardless).
  document.querySelectorAll("[data-enables]").forEach(function (box) {
    var target = document.getElementById(box.getAttribute("data-enables"));
    if (!target) return;
    var sync = function () { target.disabled = !box.checked; };
    box.addEventListener("change", sync);
    sync();
  });

  // Admin: suggest a URL slug from the product name while the slug is empty or untouched.
  document.querySelectorAll("[data-slug-from]").forEach(function (slug) {
    var source = document.getElementById(slug.getAttribute("data-slug-from"));
    if (!source) return;
    var touched = slug.value !== "";
    slug.addEventListener("input", function () { touched = true; });
    source.addEventListener("input", function () {
      if (touched) return;
      slug.value = source.value.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
    });
  });
})();
