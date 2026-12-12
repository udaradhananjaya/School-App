
const marksForm = document.querySelector("[data-marks]");
if (marksForm) {
  let dirty = false;
  const saveStatus = marksForm.querySelector("[data-save-status]");
  marksForm.addEventListener("input", (event) => {
    const input = event.target;
    if (input.matches("[data-score]") && !input.validity.badInput) {
      const status = input.closest("tr").querySelector("select");
      if (input.value !== "") status.value = "scored";
      else if (status.value === "scored") status.value = "missing";
    }
    dirty = true;
    saveStatus.textContent = marksForm.dataset.unsavedMessage;
  });
  marksForm.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !event.target.matches("[data-score]")) return;
    event.preventDefault();
    const scores = Array.from(marksForm.querySelectorAll("[data-score]"));
    const next = scores[scores.indexOf(event.target) + (event.shiftKey ? -1 : 1)];
    if (next) {
      next.focus();
      next.select();
    }
  });
  marksForm.addEventListener("submit", () => { dirty = false; });
  window.addEventListener("beforeunload", (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = true;
  });
}
