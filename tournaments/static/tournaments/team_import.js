document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-clear-team-text]");
  if (!button) {
    return;
  }

  const textarea = document.querySelector("textarea[name='team_text']");
  if (textarea) {
    textarea.value = "";
    textarea.focus();
  }
});
