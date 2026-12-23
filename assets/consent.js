(function () {
  "use strict";

  var KEY = "nextelite_analytics_consent";

  function readChoice() {
    try {
      var value = localStorage.getItem(KEY);
      if (value === "granted" || value === "denied") return value;
    } catch (err) {}
    return "";
  }

  function statusLabel(choice) {
    if (choice === "granted") return "Godtatt";
    if (choice === "denied") return "Avslått";
    return "Ikke valgt";
  }

  function updateConsent(choice) {
    if (typeof gtag === "function") {
      gtag("consent", "update", { analytics_storage: choice });
    }
  }

  function saveChoice(choice) {
    try {
      localStorage.setItem(KEY, choice);
    } catch (err) {}
    updateConsent(choice);
    hideBar();
    refreshManage();
  }

  function syncBarSpace() {
    var bar = document.querySelector("[data-consent-bar]");
    var open = !!(bar && !bar.hidden);
    document.body.classList.toggle("consent-bar-visible", open);
    if (open) {
      document.body.style.setProperty("--consent-bar-space", bar.offsetHeight + "px");
    } else {
      document.body.style.removeProperty("--consent-bar-space");
    }
  }

  function hideBar() {
    var bar = document.querySelector("[data-consent-bar]");
    if (bar) bar.hidden = true;
    syncBarSpace();
  }

  function refreshManage() {
    var status = document.querySelector("[data-consent-status]");
    if (status) status.textContent = statusLabel(readChoice());
  }

  function bindButtons(root) {
    if (!root) return;
    root.querySelectorAll("[data-consent]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var choice = btn.getAttribute("data-consent");
        if (choice === "granted" || choice === "denied") saveChoice(choice);
      });
    });
  }

  function ensureBar() {
    if (document.querySelector("[data-consent-bar]")) return;
    var bar = document.createElement("div");
    bar.className = "consent-bar";
    bar.setAttribute("data-consent-bar", "");
    bar.setAttribute("role", "dialog");
    bar.setAttribute("aria-labelledby", "consent-bar-title");
    bar.innerHTML =
      '<p id="consent-bar-title">GA4 cookies er valgfrie. Du kan si ja eller nei. <a href="/personvern/">Les mer om personvern</a>.</p>' +
      '<div class="consent-bar__actions">' +
      '<button type="button" data-consent="granted">Godta</button>' +
      '<button type="button" data-consent="denied">Avslå</button>' +
      "</div>";
    document.body.appendChild(bar);
    bindButtons(bar);
    if (readChoice()) bar.hidden = true;
    syncBarSpace();
  }

  function init() {
    ensureBar();
    bindButtons(document.querySelector("[data-consent-manage]"));
    refreshManage();
    syncBarSpace();
    window.addEventListener("resize", syncBarSpace);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
