const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector(".nav-links");
const searchToggle = document.querySelector(".search-toggle");
const searchPanel = document.querySelector("#category-search");
const searchInput = document.querySelector("#search-input");
const searchHint = document.querySelector(".search-hint");
const searchCards = [...document.querySelectorAll(".search-card")];
const emptySearch = document.querySelector(".empty-search");
const pageLoader = document.querySelector("#page-loader");
const skipLoader = document.querySelector("#skip-loader");

let loaderDismissed = false;
const loaderStartedAt = Date.now();
const loaderFailsafe = window.setTimeout(dismissLoader, 4500);

function dismissLoader() {
  if (loaderDismissed || !pageLoader) {
    return;
  }

  loaderDismissed = true;
  document.body.classList.add("is-ready");
  window.clearTimeout(loaderFailsafe);
  pageLoader.classList.add("is-hidden");
  window.setTimeout(() => pageLoader.remove(), 600);
}

function finishLoading() {
  if (loaderDismissed || !pageLoader) {
    return;
  }

  pageLoader.classList.add("is-ready");
  const minimumVisibleTime = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 950;
  const remainingTime = Math.max(0, minimumVisibleTime - (Date.now() - loaderStartedAt));

  window.setTimeout(dismissLoader, remainingTime + 450);
}

if (skipLoader) {
  skipLoader.addEventListener("click", dismissLoader);
}
window.addEventListener("load", finishLoading, { once: true });

if (document.readyState === "complete") {
  finishLoading();
}

if (menuToggle && navLinks) {
  menuToggle.addEventListener("click", () => {
    const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
    menuToggle.setAttribute("aria-expanded", String(!isExpanded));
    menuToggle.setAttribute("aria-label", isExpanded ? "Open navigation menu" : "Close navigation menu");
    navLinks.classList.toggle("is-open", !isExpanded);
  });

  navLinks.addEventListener("click", (event) => {
    if (event.target.closest("a")) {
      navLinks.classList.remove("is-open");
      menuToggle.setAttribute("aria-expanded", "false");
      menuToggle.setAttribute("aria-label", "Open navigation menu");
    }
  });
}

if (searchToggle && searchPanel) {
  searchToggle.addEventListener("click", () => {
    const isExpanded = searchToggle.getAttribute("aria-expanded") === "true";
    searchToggle.setAttribute("aria-expanded", String(!isExpanded));
    searchPanel.hidden = isExpanded;

    if (!isExpanded && searchInput) {
      searchInput.focus();
    }
  });
}

if (searchPanel) {
  searchPanel.addEventListener("submit", (event) => event.preventDefault());
}

if (searchInput) {
  searchInput.addEventListener("input", () => {
    const query = searchInput.value.trim().toLocaleLowerCase();
    if (searchCards.length === 0) {
      searchHint.textContent = query ? "Open a category to search its topics." : "";
      return;
    }

    let visibleCount = 0;
    searchCards.forEach((card) => {
      const matches = card.dataset.search.toLocaleLowerCase().includes(query);
      card.hidden = !matches;
      visibleCount += Number(matches);
    });

    if (emptySearch) {
      emptySearch.hidden = visibleCount > 0;
    }
    searchHint.textContent = query ? `${visibleCount} ${visibleCount === 1 ? "result" : "results"} found` : "";
  });
}

const currentYear = document.querySelector("#current-year");
if (currentYear) {
  currentYear.textContent = new Date().getFullYear();
}
