const studentPicker = document.querySelector("[data-class-subject-picker]");
if (studentPicker) {
  const classSelect = studentPicker.elements.namedItem("school_class");
  const subjects = studentPicker.querySelectorAll("[data-class-id]");

  function filterSubjects() {
    for (const subject of subjects) {
      const matches = subject.dataset.classId === classSelect.value;
      subject.closest("label").hidden = !matches;
      subject.disabled = !matches;
    }
  }

  classSelect.addEventListener("change", filterSubjects);
  filterSubjects();
}
