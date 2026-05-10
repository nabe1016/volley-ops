document.addEventListener("click", (event) => {
  const toggle = event.target.closest("[data-menu-toggle]");
  const menu = document.querySelector("[data-site-menu]");

  if (toggle && menu) {
    const expanded = toggle.getAttribute("aria-expanded") === "true";
    toggle.setAttribute("aria-expanded", String(!expanded));
    menu.classList.toggle("open", !expanded);
    return;
  }

  if (menu && !event.target.closest("[data-site-menu]")) {
    const openToggle = document.querySelector("[data-menu-toggle][aria-expanded='true']");
    if (openToggle) {
      openToggle.setAttribute("aria-expanded", "false");
      menu.classList.remove("open");
    }
  }
});
