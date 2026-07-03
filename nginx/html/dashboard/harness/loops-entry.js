(function () {
  if (document.querySelector("[data-ai-loops-entry]")) return;

  const link = document.createElement("a");
  link.dataset.aiLoopsEntry = "true";
  link.href = "/dashboard/harness/loops/";
  link.className = "nav-item";
  link.innerHTML = '<span class="nav-icon">LOOP</span> <span>AI Loops</span>';

  const menu = document.querySelector(".sidebar .primary-nav");
  if (menu) {
    menu.appendChild(link);
  }
})();
