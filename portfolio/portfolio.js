(function () {
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-piece-index]"));
  var lightbox = document.getElementById("portfolio-lightbox");
  if (!cards.length || !lightbox) return;

  var image = lightbox.querySelector("[data-lightbox-image]");
  var count = lightbox.querySelector("[data-lightbox-count]");
  var title = lightbox.querySelector("[data-lightbox-title]");
  var meta = lightbox.querySelector("[data-lightbox-meta]");
  var printNote = lightbox.querySelector("[data-lightbox-print]");
  var credit = lightbox.querySelector("[data-lightbox-credit]");
  var closeBtn = lightbox.querySelector("[data-lightbox-close]");
  var prevBtn = lightbox.querySelector("[data-lightbox-prev]");
  var nextBtn = lightbox.querySelector("[data-lightbox-next]");
  var lastFocus = null;
  var index = 0;

  function pieceCount() {
    return cards.length;
  }

  function pad(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function render(i) {
    index = (i + pieceCount()) % pieceCount();
    var card = cards[index];
    image.src = card.getAttribute("data-full");
    image.alt = card.getAttribute("data-alt") || "";
    count.textContent = pad(index + 1) + " / " + pad(pieceCount());
    title.textContent = card.getAttribute("data-title") || "";
    meta.textContent = card.getAttribute("data-meta") || "";
    printNote.textContent = card.getAttribute("data-print") || "";
    credit.textContent = card.getAttribute("data-credit") || "";
  }

  function openAt(i) {
    lastFocus = document.activeElement;
    render(i);
    lightbox.hidden = false;
    lightbox.classList.add("is-open");
    document.body.classList.add("portfolio-lightbox-open");
    closeBtn.focus();
  }

  function close() {
    lightbox.classList.remove("is-open");
    lightbox.hidden = true;
    document.body.classList.remove("portfolio-lightbox-open");
    image.removeAttribute("src");
    if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
  }

  cards.forEach(function (card) {
    card.addEventListener("click", function () {
      openAt(parseInt(card.getAttribute("data-piece-index"), 10) || 0);
    });
  });

  closeBtn.addEventListener("click", close);
  prevBtn.addEventListener("click", function () { render(index - 1); });
  nextBtn.addEventListener("click", function () { render(index + 1); });

  lightbox.addEventListener("click", function (event) {
    if (event.target === lightbox) close();
  });

  document.addEventListener("keydown", function (event) {
    if (!lightbox.classList.contains("is-open")) return;
    if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      render(index - 1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      render(index + 1);
    }
  });
})();
