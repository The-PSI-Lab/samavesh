const initial = document.getElementById("equipment-form-values");
const values = JSON.parse(initial.textContent);
const form = initial.closest("main").querySelector("form");
for (const [name, value] of Object.entries(values)) {
  const control = form.elements.namedItem(name);
  if (control && value !== null) {
    control.value = value;
  }
}

const metered = form.querySelector("#use-metered-utility");
metered.checked = values.metered_utility_cost != null && values.metered_utility_cost !== "";

function showField(field, visible) {
  field.hidden = !visible;
  for (const control of field.querySelectorAll("input, select")) {
    control.disabled = !visible;
  }
}

function showRelevantFields() {
  const selectedBasis = form.elements.cost_basis.value;
  for (const field of form.querySelectorAll("[data-cost-basis]")) {
    const requiredSubtype = field.dataset.pumpSubtype;
    const visible = field.dataset.costBasis.split(" ").includes(selectedBasis)
      && (!requiredSubtype || requiredSubtype.split("|").includes(form.elements.pump_type.value));
    showField(field, visible);
  }
  for (const field of form.querySelectorAll("[data-when-control]")) {
    const control = form.elements.namedItem(field.dataset.whenControl);
    showField(field, field.dataset.whenValues.split(" ").includes(control.value));
  }
  const energyMode = form.elements.energy_mode;
  const valveLoss = form.elements.allocate_valve_loss;
  const priced = Boolean(energyMode && energyMode.value !== "included"
    && (!valveLoss || valveLoss.value === "yes"));
  for (const field of form.querySelectorAll("[data-utility-price]")) {
    showField(field, priced);
  }
  showField(form.querySelector("[data-metered-cost]"), metered.checked);
}

form.addEventListener("change", showRelevantFields);
showRelevantFields();
