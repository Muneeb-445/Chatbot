import { el } from "./dom.js";

const viewLoaders = {};

// Register a function that refreshes a view each time it is opened
export function onViewOpen(viewName, loader) {
  viewLoaders[viewName] = loader;
}

export function switchView(viewName) {
  document.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
  const target = el(`view-${viewName}`);
  if (target) target.classList.remove("hidden");

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });

  viewLoaders[viewName]?.();
}

export function initNavigation() {
  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
}
