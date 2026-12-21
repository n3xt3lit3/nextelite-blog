(function () {
  "use strict";

  var data = window.NEMINEE_PORTFOLIO;
  if (!data || !data.categories) {
    return;
  }

  var categories = data.categories;
  var grid = document.getElementById("nm-grid");
  var viewer = document.getElementById("nm-viewer");
  var spreadEl = document.getElementById("nm-spread");
  var crumb = document.getElementById("nm-crumb");
  var barCat = document.getElementById("nm-bar-cat");
  var barCount = document.getElementById("nm-bar-count");
  var viewAll = document.getElementById("nm-view-all");
  var navLinks = document.querySelectorAll("[data-nav]");
  var viewButtons = document.querySelectorAll("[data-view]");
  var mobileQuery = window.matchMedia("(max-width: 767px)");

  var state = {
    view: "overview",
    categoryId: categories[0].id,
    spreadIndex: 0,
    plateSide: 0
  };

  var touchStartX = 0;
  var touchStartY = 0;

  function pad(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function categoryById(id) {
    for (var i = 0; i < categories.length; i += 1) {
      if (categories[i].id === id) {
        return categories[i];
      }
    }
    return null;
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function templateMarkup(item) {
    var kicker = escapeHtml(item.kicker);
    var title = escapeHtml(item.title);
    var meta = escapeHtml(item.meta);
    var line = escapeHtml(item.line);
    var t = item.template;

    if (t === "monde-split") {
      return (
        '<div class="nm-split">' +
          '<div class="nm-split__top"><p class="nm-display">' + title + "</p></div>" +
          '<div class="nm-split__bot"><p class="nm-kicker">' + kicker + '</p><p class="nm-line">' + line + "</p><p class=\"nm-meta\">" + meta + "</p></div>" +
        "</div>"
      );
    }

    if (t === "uomo-masthead" || t === "edit-coral") {
      return (
        '<div class="nm-field" aria-hidden="true"></div>' +
        '<div class="nm-mast"><p class="nm-kicker">' + kicker + '</p><p class="nm-display">' + title + '</p><p class="nm-meta">' + meta + "</p></div>"
      );
    }

    if (t === "uomo-column" || t === "edit-rule") {
      return (
        '<div class="nm-col" aria-hidden="true"></div>' +
        '<div class="nm-stack"><p class="nm-kicker">' + kicker + '</p><p class="nm-display">' + title + '</p><p class="nm-meta">' + meta + "</p></div>"
      );
    }

    if (t === "uomo-band" || t === "edit-caption") {
      return (
        '<div class="nm-band" aria-hidden="true"></div>' +
        '<div class="nm-body"><p class="nm-kicker">' + kicker + '</p><p class="nm-display">' + title + '</p><p class="nm-line">' + line + '</p><p class="nm-meta">' + meta + "</p></div>"
      );
    }

    if (t === "art-grid") {
      return (
        '<p class="nm-kicker">' + kicker + "</p>" +
        '<div class="nm-cells" aria-hidden="true"><span></span><span></span><span></span><span></span></div>' +
        '<p class="nm-display">' + title + '</p><p class="nm-meta">' + meta + "</p>"
      );
    }

    if (t === "art-line") {
      return (
        '<p class="nm-kicker">' + kicker + "</p>" +
        '<div class="nm-rule" aria-hidden="true"></div>' +
        '<p class="nm-display">' + title + '</p><p class="nm-meta">' + meta + "</p>"
      );
    }

    if (t === "film-bars" || t === "film-still") {
      return (
        '<div class="nm-bar-top" aria-hidden="true"></div>' +
        '<div class="nm-gate"><p class="nm-kicker">' + kicker + '</p><p class="nm-display">' + title + '</p><p class="nm-meta">' + meta + "</p></div>" +
        '<div class="nm-bar-bot" aria-hidden="true"></div>'
      );
    }

    if (t === "art-type" || t === "monde-n") {
      return (
        '<p class="nm-kicker">' + kicker + "</p>" +
        '<p class="nm-mono" aria-hidden="true">N</p>' +
        '<div><p class="nm-display">' + title + '</p><p class="nm-line">' + line + '</p><p class="nm-meta">' + meta + "</p></div>"
      );
    }

    if (t === "edit-stack") {
      return (
        '<p class="nm-kicker">' + kicker + "</p>" +
        '<p class="nm-display">' + title + "</p>" +
        '<p class="nm-display">' + title + "</p>" +
        '<p class="nm-meta">' + meta + "</p>"
      );
    }

    return (
      '<p class="nm-kicker">' + kicker + "</p>" +
      '<p class="nm-display">' + title + "</p>" +
      '<p class="nm-line">' + line + "</p>" +
      '<p class="nm-meta">' + meta + "</p>"
    );
  }

  function plateNode(item, extraClass) {
    var figure = document.createElement("figure");
    figure.className = "nm-plate nm-tpl-" + item.template + (extraClass ? " " + extraClass : "");

    if (item.image) {
      var img = document.createElement("img");
      img.className = "nm-plate__photo" + (item.fit === "contain" ? " nm-plate__photo--contain" : "");
      img.src = item.image;
      img.alt = item.alt || item.title || "Neminee plate";
      figure.appendChild(img);
      return figure;
    }

    var art = document.createElement("div");
    art.className = "nm-plate__art";
    art.innerHTML = templateMarkup(item);
    figure.appendChild(art);
    figure.setAttribute("role", "img");
    figure.setAttribute("aria-label", item.alt || item.title || "Neminee plate");
    return figure;
  }

  function setNav(active) {
    for (var i = 0; i < navLinks.length; i += 1) {
      var key = navLinks[i].getAttribute("data-nav");
      var on = (active === "viewer" && key === "portfolios") || key === active;
      navLinks[i].classList.toggle("is-active", on);
    }
    for (var j = 0; j < viewButtons.length; j += 1) {
      var view = viewButtons[j].getAttribute("data-view");
      var pressed = (active === "viewer" && view === "spread") || (active !== "viewer" && view === "overview");
      viewButtons[j].classList.toggle("is-active", pressed);
      viewButtons[j].setAttribute("aria-pressed", pressed ? "true" : "false");
    }
  }

  function setCrumb(parts) {
    var html = '<a href="../index.html">Home</a>';
    for (var i = 0; i < parts.length; i += 1) {
      html += ' <span aria-hidden="true"> &gt; </span> ';
      if (parts[i].href) {
        html += '<a href="' + parts[i].href + '">' + escapeHtml(parts[i].label) + "</a>";
      } else {
        html += "<span>" + escapeHtml(parts[i].label) + "</span>";
      }
    }
    crumb.innerHTML = html;
  }

  function renderGrid() {
    grid.innerHTML = "";
    categories.forEach(function (category) {
      var card = document.createElement("a");
      card.className = "nm-card";
      card.href = "#" + category.id;
      card.setAttribute("data-category", category.id);
      card.appendChild(plateNode(category.cover));
      var label = document.createElement("span");
      label.className = "nm-card__label";
      label.textContent = category.label;
      card.appendChild(label);
      grid.appendChild(card);
    });
  }

  function currentCategory() {
    return categoryById(state.categoryId) || categories[0];
  }

  function renderSpread() {
    var category = currentCategory();
    var spread = category.spreads[state.spreadIndex];
    var mobile = mobileQuery.matches;
    spreadEl.innerHTML = "";
    spread.plates.forEach(function (item, index) {
      var hide = mobile && index !== state.plateSide;
      spreadEl.appendChild(plateNode(item, hide ? "nm-plate--hide-mobile" : ""));
    });
    barCat.textContent = category.label;
    barCount.textContent = "[ " + pad(state.spreadIndex + 1) + " / " + pad(category.spreads.length) + " ]";
  }

  function showOverview(updateHash) {
    state.view = "overview";
    document.body.classList.remove("is-viewer");
    viewer.hidden = true;
    setNav("overview");
    setCrumb([{ label: "Neminee" }]);
    if (updateHash && location.hash) {
      history.pushState({ view: "overview" }, "", location.pathname + location.search);
    }
  }

  function showViewer(categoryId, spreadIndex, plateSide, updateHash) {
    var category = categoryById(categoryId) || categories[0];
    var max = category.spreads.length - 1;
    state.view = "viewer";
    state.categoryId = category.id;
    state.spreadIndex = Math.max(0, Math.min(max, spreadIndex || 0));
    state.plateSide = plateSide ? 1 : 0;
    document.body.classList.add("is-viewer");
    viewer.hidden = false;
    renderSpread();
    setNav("viewer");
    setCrumb([
      { label: "Neminee", href: "#top" },
      { label: "Portfolios" }
    ]);
    if (updateHash) {
      var hash = "#" + category.id;
      if (state.spreadIndex > 0) {
        hash += "/" + (state.spreadIndex + 1);
      }
      if (location.hash !== hash) {
        history.pushState({ view: "viewer" }, "", hash);
      }
    }
    window.scrollTo(0, 0);
  }

  function step(delta) {
    if (state.view !== "viewer") {
      return;
    }
    var category = currentCategory();
    if (mobileQuery.matches) {
      var nextSide = state.plateSide + delta;
      var nextSpread = state.spreadIndex;
      if (nextSide > 1) {
        nextSide = 0;
        nextSpread += 1;
      } else if (nextSide < 0) {
        nextSide = 1;
        nextSpread -= 1;
      }
      if (nextSpread < 0) {
        nextSpread = category.spreads.length - 1;
        nextSide = 1;
      } else if (nextSpread >= category.spreads.length) {
        nextSpread = 0;
        nextSide = 0;
      }
      showViewer(category.id, nextSpread, nextSide, true);
      return;
    }
    var index = state.spreadIndex + delta;
    if (index < 0) {
      index = category.spreads.length - 1;
    } else if (index >= category.spreads.length) {
      index = 0;
    }
    showViewer(category.id, index, 0, true);
  }

  function parseHash() {
    var raw = (location.hash || "").replace(/^#/, "");
    if (!raw || raw === "top" || raw === "overview" || raw === "portfolios" || raw === "biography") {
      return null;
    }
    var bits = raw.split("/");
    var category = categoryById(bits[0]);
    if (!category) {
      return null;
    }
    var spreadNumber = bits[1] ? parseInt(bits[1], 10) : 1;
    if (!spreadNumber || spreadNumber < 1) {
      spreadNumber = 1;
    }
    return {
      categoryId: category.id,
      spreadIndex: spreadNumber - 1
    };
  }

  function applyRoute() {
    var route = parseHash();
    if (route) {
      showViewer(route.categoryId, route.spreadIndex, 0, false);
      return;
    }
    showOverview(false);
    if (location.hash === "#biography") {
      setNav("bio");
      var bio = document.getElementById("biography");
      if (bio) {
        bio.scrollIntoView();
      }
    } else if (location.hash === "#portfolios") {
      setNav("portfolios");
      var portfolios = document.getElementById("portfolios");
      if (portfolios) {
        portfolios.scrollIntoView();
      }
    }
  }

  renderGrid();
  applyRoute();

  grid.addEventListener("click", function (event) {
    var card = event.target.closest("[data-category]");
    if (!card) {
      return;
    }
    event.preventDefault();
    showViewer(card.getAttribute("data-category"), 0, 0, true);
  });

  viewAll.addEventListener("click", function () {
    showOverview(true);
    var portfolios = document.getElementById("portfolios");
    if (portfolios) {
      portfolios.scrollIntoView();
    }
    setNav("portfolios");
  });

  viewer.addEventListener("click", function (event) {
    var stepBtn = event.target.closest("[data-step]");
    if (stepBtn) {
      step(parseInt(stepBtn.getAttribute("data-step"), 10));
    }
  });

  viewButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      if (button.getAttribute("data-view") === "spread") {
        showViewer(state.categoryId || categories[0].id, 0, 0, true);
      } else {
        showOverview(true);
        setNav("portfolios");
      }
    });
  });

  document.querySelectorAll("[data-nav]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      var key = link.getAttribute("data-nav");
      if (key === "overview") {
        event.preventDefault();
        showOverview(true);
        window.scrollTo(0, 0);
      } else if (key === "portfolios") {
        event.preventDefault();
        showOverview(true);
        setNav("portfolios");
        var portfolios = document.getElementById("portfolios");
        if (portfolios) {
          portfolios.scrollIntoView();
        }
        history.pushState({ view: "overview" }, "", "#portfolios");
      } else if (key === "bio") {
        event.preventDefault();
        showOverview(true);
        setNav("bio");
        var bio = document.getElementById("biography");
        if (bio) {
          bio.scrollIntoView();
        }
        history.pushState({ view: "overview" }, "", "#biography");
      }
    });
  });

  document.addEventListener("keydown", function (event) {
    if (state.view !== "viewer") {
      return;
    }
    if (event.key === "Escape") {
      showOverview(true);
    } else if (event.key === "ArrowRight") {
      step(1);
    } else if (event.key === "ArrowLeft") {
      step(-1);
    }
  });

  viewer.addEventListener("touchstart", function (event) {
    if (!event.changedTouches.length) {
      return;
    }
    touchStartX = event.changedTouches[0].clientX;
    touchStartY = event.changedTouches[0].clientY;
  }, { passive: true });

  viewer.addEventListener("touchend", function (event) {
    if (!event.changedTouches.length || state.view !== "viewer") {
      return;
    }
    var dx = event.changedTouches[0].clientX - touchStartX;
    var dy = event.changedTouches[0].clientY - touchStartY;
    if (Math.abs(dx) < 40 || Math.abs(dx) < Math.abs(dy)) {
      return;
    }
    step(dx < 0 ? 1 : -1);
  }, { passive: true });

  window.addEventListener("popstate", applyRoute);
  window.addEventListener("hashchange", applyRoute);
  mobileQuery.addEventListener("change", function () {
    if (state.view === "viewer") {
      renderSpread();
    }
  });
})();
