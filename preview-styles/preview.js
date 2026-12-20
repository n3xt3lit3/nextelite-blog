(function () {
  var body = document.body;
  var buttons = document.querySelectorAll("[data-lang-btn]");

  function setLang(lang) {
    body.setAttribute("data-lang", lang);
    document.documentElement.lang = lang === "en" ? "en" : "no";
    buttons.forEach(function (btn) {
      var active = btn.getAttribute("data-lang-btn") === lang;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  buttons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      setLang(btn.getAttribute("data-lang-btn"));
    });
  });

  var copyBtn = document.querySelector("[data-copy-url]");
  var toast = document.querySelector("[data-toast]");
  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var url = window.location.href;
      var done = function () {
        if (!toast) return;
        toast.classList.add("is-on");
        window.setTimeout(function () {
          toast.classList.remove("is-on");
        }, 1800);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done).catch(done);
      } else {
        done();
      }
    });
  }

  var bookmark = document.querySelector("[data-bookmark]");
  if (bookmark) {
    bookmark.addEventListener("click", function () {
      var on = bookmark.getAttribute("aria-pressed") === "true";
      bookmark.setAttribute("aria-pressed", on ? "false" : "true");
    });
  }
})();
