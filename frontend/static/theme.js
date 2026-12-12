(() => {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  let preference = null;
  try {
    preference = localStorage.getItem("school-theme");
  } catch {
    // The system preference still works if browser storage is unavailable.
  }
  if (preference !== "light" && preference !== "dark") preference = null;

  function apply() {
    const systemTheme = system.matches ? "dark" : "light";
    root.dataset.theme = preference ?? systemTheme;
    const button = document.querySelector("[data-theme-toggle]");
    if (!button) return;
    const opposite = root.dataset.theme === "dark" ? "light" : "dark";
    const action = opposite === systemTheme ? "system" : opposite;
    button.querySelector("[data-theme-label]").textContent = button.dataset[action];
    button.hidden = false;
    button.onclick = () => {
      preference = action === "system" ? null : action;
      try {
        if (preference === null) localStorage.removeItem("school-theme");
        else localStorage.setItem("school-theme", preference);
      } catch {
        // The current page can still change themes.
      }
      apply();
    };
  }

  apply();
  document.addEventListener("DOMContentLoaded", apply);
  system.addEventListener("change", apply);
})();
