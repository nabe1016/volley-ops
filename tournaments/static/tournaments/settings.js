function syncLunchBreakInput() {
  const enabled = document.querySelector("input[name='lunch_break_choice'][value='true']");
  const minutes = document.querySelector("input[name='lunch_break_minutes']");
  if (!enabled || !minutes) {
    return;
  }

  minutes.disabled = !enabled.checked;
}

document.addEventListener("change", (event) => {
  if (event.target.matches("input[name='lunch_break_choice']")) {
    syncLunchBreakInput();
  }
});

document.addEventListener("DOMContentLoaded", syncLunchBreakInput);
