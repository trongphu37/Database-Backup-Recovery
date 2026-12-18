// Apply the chosen palette before the first paint, including on page reload.
(() => {
  const key = "bookstore.theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  let choice = "system";

  function apply(value) {
    choice = ["light", "dark"].includes(value) ? value : "system";
    document.documentElement.dataset.theme = choice === "system"
      ? (system.matches ? "dark" : "light") : choice;
    const radio = document.querySelector('input[name="theme"][value="' + choice + '"]');
    if (radio) radio.checked = true;
  }

  try { choice = localStorage.getItem(key); } catch { /* Storage may be disabled. */ }
  apply(choice);
  system.addEventListener("change", () => apply(choice));
  window.addEventListener("storage", e => {
    if (e.key === key || e.key === null) apply(e.newValue);
  });
  document.addEventListener("DOMContentLoaded", () => {
    apply(choice);
    document.querySelector(".theme").addEventListener("change", e => {
      apply(e.target.value);
      try { localStorage.setItem(key, choice); } catch { /* Keep this tab's choice. */ }
    });
  });
})();
