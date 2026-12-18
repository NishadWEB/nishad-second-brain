(function () {
  "use strict";

  var THEME_KEY = "nishad_theme";
  var root = document.documentElement;

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (err) {
      // Ignore storage errors in restricted environments.
    }
  }

  function toggleTheme() {
    var current = root.getAttribute("data-theme") === "light" ? "light" : "dark";
    applyTheme(current === "dark" ? "light" : "dark");
  }

  var desktopToggle = document.getElementById("theme-toggle");
  var mobileToggle = document.getElementById("theme-toggle-mobile");

  if (desktopToggle) {
    desktopToggle.addEventListener("click", toggleTheme);
  }
  if (mobileToggle) {
    mobileToggle.addEventListener("click", toggleTheme);
  }

  // Mobile navigation drawer
  var menuBtn = document.getElementById("mobile-menu-toggle");
  var drawer = document.getElementById("mobile-nav-drawer");

  if (menuBtn && drawer) {
    menuBtn.addEventListener("click", function () {
      var isHidden = drawer.hasAttribute("hidden");
      if (isHidden) {
        drawer.removeAttribute("hidden");
        menuBtn.setAttribute("aria-expanded", "true");
      } else {
        drawer.setAttribute("hidden", "");
        menuBtn.setAttribute("aria-expanded", "false");
      }
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !drawer.hasAttribute("hidden")) {
        drawer.setAttribute("hidden", "");
        menuBtn.setAttribute("aria-expanded", "false");
        menuBtn.focus();
      }
    });
  }
})();
