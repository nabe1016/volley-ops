function applyScheduleDisplay(value, { updateUrl = false } = {}) {
  const selectedCourtId = value.startsWith("court-") ? value.replace("court-", "") : null;

  document.querySelectorAll("[data-schedule-row]").forEach((row) => {
    let visibleMatches = 0;
    row.querySelectorAll("[data-court-id]").forEach((match) => {
      const shouldShow = !selectedCourtId || match.dataset.courtId === selectedCourtId;
      match.hidden = !shouldShow;
      if (shouldShow) {
        visibleMatches += 1;
      }
    });
    row.hidden = visibleMatches === 0;
  });

  if (updateUrl) {
    const url = new URL(window.location.href);
    if (value === "all") {
      url.searchParams.delete("display");
    } else {
      url.searchParams.set("display", value);
    }
    window.history.replaceState({}, "", url);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const select = document.querySelector("[data-schedule-display]");
  if (!select) {
    return;
  }

  applyScheduleDisplay(select.value);
  select.addEventListener("change", () => {
    applyScheduleDisplay(select.value, { updateUrl: true });
  });
});
