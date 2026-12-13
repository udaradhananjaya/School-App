(() => {
  const root = document.documentElement;
  if (root.dataset.theme !== "system") return;
  const system = matchMedia("(prefers-color-scheme: dark)");
  const apply = () => { root.dataset.theme = system.matches ? "dark" : "light"; };
  apply();
  system.addEventListener("change", apply);
})();
