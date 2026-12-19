for (const picker of document.querySelectorAll("[data-filter-choices]")) {
  const search = picker.querySelector("[data-choice-search]");
  const input = search.querySelector("input");
  const list = picker.querySelector(".assignment-choices");
  const empty = picker.querySelector("[data-choice-empty]");
  const choices = Array.from(list.querySelectorAll("label"), (label) => ({
    label,
    text: label.textContent.normalize().toLocaleLowerCase(),
  }));

  if (!choices.length) continue;
  search.hidden = false;

  input.addEventListener("input", () => {
    const terms = input.value.normalize().toLocaleLowerCase().trim().split(/\s+/);
    let anyVisible = false;
    for (const { label, text } of choices) {
      const matches = terms.every((term) => text.includes(term));
      label.hidden = !matches;
      anyVisible ||= matches;
    }
    list.hidden = !anyVisible;
    empty.hidden = anyVisible;
    list.scrollTop = 0;
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) event.preventDefault();
  });
}
