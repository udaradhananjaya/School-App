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

  if (picker.hasAttribute("data-selected-first")) {
    // Django's flat checkbox widget wraps each label in a row of its own.
    const options = choices.map(({ label }) => ({
      row: label.parentElement,
      checkbox: label.querySelector("input[type=checkbox]"),
    }));
    const container = options[0].row.parentElement;

    function showSelectedFirst() {
      const focused = document.activeElement;
      const ordered = [...options].sort((a, b) => Number(b.checkbox.checked) - Number(a.checkbox.checked));
      let next = null;
      for (const { row } of ordered.reverse()) {
        if (row.nextElementSibling !== next) container.insertBefore(row, next);
        next = row;
      }
      if (list.contains(focused) && document.activeElement !== focused) {
        focused.focus({ preventScroll: true });
      }
    }

    list.addEventListener("change", showSelectedFirst);
    showSelectedFirst();
  }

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
