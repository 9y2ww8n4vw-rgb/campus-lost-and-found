/* Apply the saved theme before the page paints, so there is no white flash. */
(function () {
  try {
    if (localStorage.getItem("campus-theme") === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
      var meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute("content", "#18191a");
    }
  } catch (e) { }
})();
