function syncLunchBreakInput() {
  const enabled = document.querySelector("input[name='lunch_break_choice'][value='true']");
  const minutes = document.querySelector("input[name='lunch_break_minutes']");
  if (!enabled || !minutes) {
    return;
  }

  let hiddenValue = document.querySelector("input[name='lunch_break_minutes_saved']");
  if (!hiddenValue) {
    hiddenValue = document.createElement("input");
    hiddenValue.type = "hidden";
    hiddenValue.name = "lunch_break_minutes_saved";
    minutes.form.appendChild(hiddenValue);
  }

  if (enabled.checked) {
    minutes.disabled = false;
    minutes.value = minutes.dataset.savedValue || hiddenValue.value || minutes.value || "45";
    hiddenValue.value = minutes.value;
    return;
  }

  minutes.dataset.savedValue = minutes.value || minutes.dataset.savedValue || hiddenValue.value || "45";
  hiddenValue.value = minutes.dataset.savedValue;
  minutes.value = "";
  minutes.disabled = true;
}

document.addEventListener("change", (event) => {
  if (event.target.matches("input[name='lunch_break_choice']")) {
    syncLunchBreakInput();
  }
  if (event.target.matches("input[name='lunch_break_minutes']")) {
    event.target.dataset.savedValue = event.target.value;
    const hiddenValue = document.querySelector("input[name='lunch_break_minutes_saved']");
    if (hiddenValue) {
      hiddenValue.value = event.target.value;
    }
  }
});

document.addEventListener("DOMContentLoaded", syncLunchBreakInput);
