const initial = document.getElementById("equipment-form-values");
const values = JSON.parse(initial.textContent);
const form = initial.closest("main").querySelector("form");
for (const [name, value] of Object.entries(values)) {
  const control = form.elements.namedItem(name);
  if (control && value !== null) {
    control.value = value;
  }
}

function showRelevantCostFields() {
  for (const field of form.querySelectorAll("[data-cost-basis]")) {
    const selectedBasis = form.elements.cost_basis.value;
    const requiredSubtype = field.dataset.pumpSubtype;
    const visible = field.dataset.costBasis.split(" ").includes(selectedBasis)
      && (!requiredSubtype || requiredSubtype.split("|").includes(form.elements.pump_type.value));
    field.hidden = !visible;
    for (const control of field.querySelectorAll("input, select")) {
      control.disabled = !visible;
    }
  }
}

form.addEventListener("change", showRelevantCostFields);
showRelevantCostFields();
