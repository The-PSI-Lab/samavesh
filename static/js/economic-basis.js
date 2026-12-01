const economicBasis = document.getElementById("project_basis");
if (economicBasis) {
  const fields = document.querySelectorAll("[data-baseline]");
  function updateBaselineFields() {
    const hidden = economicBasis.value !== "brownfield";
    fields.forEach((field) => {
      field.hidden = hidden;
      field.querySelectorAll("input").forEach((input) => { input.disabled = hidden; });
    });
  }
  economicBasis.addEventListener("change", updateBaselineFields);
  updateBaselineFields();
}
