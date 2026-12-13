
const marksForm = document.querySelector("[data-marks]");
if (marksForm) {
  let dirty = false;
  const saveStatus = marksForm.querySelector("[data-save-status]");
  const scores = Array.from(marksForm.querySelectorAll("[data-score]"));
  const nextButton = marksForm.querySelector("[data-next-score]");
  let lastScore = -1;

  function markDirty() {
    dirty = true;
    saveStatus.textContent = marksForm.dataset.unsavedMessage;
  }

  function focusScore(index) {
    const score = scores[index];
    if (!score) return;
    score.focus();
    score.select();
  }

  if (nextButton) {
    nextButton.hidden = false;
    nextButton.addEventListener("click", () => focusScore(lastScore + 1));
    marksForm.addEventListener("focusin", (event) => {
      const index = scores.indexOf(event.target);
      if (index === -1) return;
      lastScore = index;
      nextButton.disabled = index === scores.length - 1;
    });
  }
  marksForm.addEventListener("input", (event) => {
    const input = event.target;
    if (input.matches("[data-member-pick], [data-bulk-group], [data-member-select-all]")) return;
    if (input.matches("[data-score]") && !input.validity.badInput) {
      const status = input.closest("tr").querySelector("select");
      if (input.value !== "") status.value = "scored";
      else if (status.value === "scored") status.value = "missing";
    }
    markDirty();
  });

  const bulk = marksForm.querySelector("[data-bulk-controls]");
  if (bulk) {
    const target = bulk.querySelector("[data-bulk-group]");
    const assign = bulk.querySelector("[data-bulk-assign]");
    const randomAssign = bulk.querySelector("[data-bulk-random]");
    const selectAll = bulk.querySelector("[data-member-select-all]");
    const status = bulk.querySelector("[data-bulk-status]");
    const members = Array.from(marksForm.querySelectorAll("[data-member-pick]"), (pick) => ({
      pick,
      group: pick.closest("[data-member]").querySelector("select"),
    }));
    const groupIds = Array.from(target.options, (option) => option.value).filter(Boolean);
    if (members.length) bulk.hidden = false;
    for (const { pick } of members) pick.hidden = false;

    function selectedMembers() {
      return members.filter(({ pick }) => pick.checked);
    }

    function updateBulkControls() {
      const count = selectedMembers().length;
      selectAll.checked = count === members.length && count > 0;
      selectAll.indeterminate = count > 0 && count < members.length;
      assign.disabled = !target.value || !count;
      randomAssign.disabled = !groupIds.length || !count;
    }

    function applyAssignments(selection, destinationFor) {
      let changed = false;
      for (const { pick, group } of selection) {
        const destination = destinationFor();
        if (group.value !== destination) {
          group.value = destination;
          changed = true;
        }
        pick.checked = false;
      }
      if (changed) {
        markDirty();
        status.textContent = bulk.dataset.updatedMessage;
      }
      selectAll.focus();
      updateBulkControls();
    }

    function shuffle(items) {
      for (let index = items.length - 1; index > 0; index--) {
        const swap = Math.floor(Math.random() * (index + 1));
        [items[index], items[swap]] = [items[swap], items[index]];
      }
      return items;
    }

    bulk.closest("[data-group-membership]").addEventListener("change", updateBulkControls);
    selectAll.addEventListener("change", () => {
      for (const { pick } of members) pick.checked = selectAll.checked;
    });
    assign.addEventListener("click", () => applyAssignments(selectedMembers(), () => target.value));
    randomAssign.addEventListener("click", () => {
      const sizes = new Map(shuffle([...groupIds]).map((id) => [id, 0]));
      for (const { pick, group } of members) {
        if (!pick.checked && sizes.has(group.value)) sizes.set(group.value, sizes.get(group.value) + 1);
      }
      applyAssignments(shuffle(selectedMembers()), () => {
        // Start with the least populated group, breaking ties in shuffled order.
        let destination;
        for (const [id, size] of sizes) {
          if (destination === undefined || size < sizes.get(destination)) destination = id;
        }
        sizes.set(destination, sizes.get(destination) + 1);
        return destination;
      });
    });
    updateBulkControls();
  }
  marksForm.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !event.target.matches("[data-score]")) return;
    event.preventDefault();
    focusScore(scores.indexOf(event.target) + (event.shiftKey ? -1 : 1));
  });
  marksForm.addEventListener("submit", () => { dirty = false; });
  window.addEventListener("beforeunload", (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = true;
  });
}
