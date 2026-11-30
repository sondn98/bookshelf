// Light/dark switch (FR-10). Choice is kept in localStorage, never in a cookie.
(function () {
  "use strict";
  var root = document.documentElement;
  var KEY = "theme";
  var stored = null;
  try {
    stored = window.localStorage.getItem(KEY);
  } catch (e) {
    stored = null;
  }
  if (stored === "light" || stored === "dark") {
    root.setAttribute("data-theme", stored);
  }

  function label(button) {
    var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
    button.textContent = next === "light" ? "Light mode" : "Dark mode";
    button.setAttribute("aria-label", "Switch to " + next + " mode");
  }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-toggle");
    if (!button) return;
    label(button);
    button.hidden = false;
    button.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      try {
        window.localStorage.setItem(KEY, next);
      } catch (e) {
        /* storage unavailable: theme applies to this page only */
      }
      label(button);
    });
  });
})();
