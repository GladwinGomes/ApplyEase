// Shared navbar, footer, and alert helpers for all frontend pages.
document.addEventListener("DOMContentLoaded", () => {
  const currentPage = window.location.pathname.split("/").pop() || "index.html";
  const isLoggedIn = Boolean(localStorage.getItem("applyease_token"));

  const navLink = (href, label) => {
    const active = currentPage === href ? "active fw-semibold" : "";
    return `<li class="nav-item"><a class="nav-link ${active}" href="${href}">${label}</a></li>`;
  };

  const navbarEl = document.getElementById("app-navbar");
  if (navbarEl) {
    navbarEl.innerHTML = `
      <nav class="navbar navbar-expand-lg navbar-dark bg-primary shadow-sm">
        <div class="container">
          <a class="navbar-brand fw-bold" href="index.html">
            <i class="bi bi-briefcase-fill me-2"></i>ApplyEase
          </a>
          <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav">
            <span class="navbar-toggler-icon"></span>
          </button>
          <div class="collapse navbar-collapse" id="mainNav">
            <ul class="navbar-nav me-auto mb-2 mb-lg-0">
              ${navLink("jobs.html", "Jobs")}
              ${navLink("tracker.html", "Tracker")}
              ${navLink("ai-tools.html", "AI Tools")}
              ${navLink("profile.html", "Profile")}
              ${navLink("dashboard.html", "Dashboard")}
            </ul>
            <div class="d-flex gap-2">
              ${
                isLoggedIn
                  ? `<button id="logoutBtn" class="btn btn-outline-light btn-sm">Log Out</button>`
                  : `<a href="login.html" class="btn btn-outline-light btn-sm">Log In</a>
                     <a href="signup.html" class="btn btn-light btn-sm text-primary fw-semibold">Sign Up</a>`
              }
            </div>
          </div>
        </div>
      </nav>
    `;

    const logoutBtn = document.getElementById("logoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        try {
          await api.post("/auth/logout/");
        } catch (_) {
          // Clear local token even if backend session already expired
        }
        api.clearToken();
        window.location.href = "login.html";
      });
    }
  }

  const footerEl = document.getElementById("app-footer");
  if (footerEl) {
    footerEl.innerHTML = `
      <footer class="bg-light text-center text-muted py-3 mt-auto border-top">
        <div class="container">
          <small>&copy; 2027 ApplyEase &middot; Decoupled Frontend + Django REST API</small>
        </div>
      </footer>
    `;
  }
});

function showAlert(containerId, message, type = "info") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `
    <div class="alert alert-${type} alert-dismissible fade show" role="alert">
      ${message}
      <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    </div>
  `;
}
