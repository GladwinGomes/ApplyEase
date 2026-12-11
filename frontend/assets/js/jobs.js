// Job Board & Job Detail frontend logic powered by /api/jobs/
document.addEventListener("DOMContentLoaded", () => {
  const jobsGrid = document.getElementById("jobsGrid");
  const jobDetailContainer = document.getElementById("jobDetailContainer");

  if (jobsGrid) {
    initJobBoard();
  }
  if (jobDetailContainer) {
    initJobDetail();
  }
});

let currentPage = 1;

async function initJobBoard() {
  const filterForm = document.getElementById("jobFilterForm");
  const clearBtn = document.getElementById("clearFiltersBtn");

  if (filterForm) {
    filterForm.addEventListener("submit", (e) => {
      e.preventDefault();
      currentPage = 1;
      loadJobs();
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      filterForm.reset();
      currentPage = 1;
      loadJobs();
    });
  }

  loadJobs();
}

async function loadJobs() {
  const jobsGrid = document.getElementById("jobsGrid");
  const countEl = document.getElementById("jobsCount");
  const paginationEl = document.getElementById("jobsPagination");

  const params = new URLSearchParams({ page: currentPage });
  const search = document.getElementById("searchInput")?.value.trim();
  const location = document.getElementById("locationInput")?.value.trim();
  const jobType = document.getElementById("jobTypeSelect")?.value;
  const workMode = document.getElementById("workModeSelect")?.value;
  const skills = document.getElementById("skillsInput")?.value.trim();

  if (search) params.set("search", search);
  if (location) params.set("location", location);
  if (jobType) params.set("job_type", jobType);
  if (workMode) params.set("work_mode", workMode);
  if (skills) params.set("skills", skills);

  jobsGrid.innerHTML = `<div class="col-12 text-center py-5 text-muted">Loading jobs...</div>`;

  try {
    const data = await api.get(`/jobs/?${params.toString()}`);
    const jobs = data.results || [];
    const total = data.count ?? jobs.length;

    if (countEl) {
      countEl.textContent = `Browse and filter ${total} open position${total === 1 ? "" : "s"}`;
    }

    if (!jobs.length) {
      jobsGrid.innerHTML = `
        <div class="col-12">
          <div class="card border-0 shadow-sm text-center py-5">
            <div class="card-body">
              <i class="bi bi-search display-4 text-muted mb-3 d-block"></i>
              <h5>No jobs found</h5>
              <p class="text-muted mb-0">Try adjusting your search or filter criteria.</p>
            </div>
          </div>
        </div>
      `;
      if (paginationEl) paginationEl.innerHTML = "";
      return;
    }

    jobsGrid.innerHTML = jobs
      .map((job) => {
        const skillBadges = (job.skills || [])
          .slice(0, 5)
          .map(
            (s) =>
              `<span class="badge rounded-pill bg-primary bg-opacity-10 text-primary fw-normal">${escapeHtml(s)}</span>`
          )
          .join("");
        const extraSkills =
          (job.skills || []).length > 5
            ? `<span class="badge rounded-pill bg-light text-muted border">+${job.skills.length - 5}</span>`
            : "";

        return `
          <div class="col">
            <div class="card h-100 shadow-sm border-0 job-card">
              <div class="card-body d-flex flex-column">
                <div class="d-flex justify-content-between align-items-start mb-2">
                  <div>
                    <h5 class="card-title mb-1">
                      <a href="job-detail.html?id=${job.id}" class="text-decoration-none text-dark fw-semibold">
                        ${escapeHtml(job.title)}
                      </a>
                    </h5>
                    <p class="text-primary fw-medium mb-0 small">${escapeHtml(job.company_name || "")}</p>
                  </div>
                  <span class="badge bg-light text-dark border text-capitalize">${escapeHtml(job.work_mode || "")}</span>
                </div>
                <div class="text-muted small mb-3">
                  ${job.location ? `<span class="me-3"><i class="bi bi-geo-alt me-1"></i>${escapeHtml(job.location)}</span>` : ""}
                  <span class="text-capitalize"><i class="bi bi-clock me-1"></i>${escapeHtml(job.job_type || "")}</span>
                </div>
                <div class="mb-3 d-flex flex-wrap gap-1">${skillBadges}${extraSkills}</div>
                <div class="d-flex justify-content-between align-items-center pt-2 border-top mt-auto">
                  <small class="text-muted">${new Date(job.posted_date).toLocaleDateString()}</small>
                  <div class="d-flex gap-1">
                    <a href="job-detail.html?id=${job.id}" class="btn btn-sm btn-outline-primary">View</a>
                    <a href="ai-tools.html?job_id=${job.id}" class="btn btn-sm btn-outline-success" title="Match Score">
                      <i class="bi bi-stars"></i>
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    if (paginationEl) {
      paginationEl.innerHTML = `
        <ul class="pagination justify-content-center">
          <li class="page-item ${data.previous ? "" : "disabled"}">
            <button class="page-link" id="prevPageBtn">Previous</button>
          </li>
          <li class="page-item disabled">
            <span class="page-link">Page ${currentPage}</span>
          </li>
          <li class="page-item ${data.next ? "" : "disabled"}">
            <button class="page-link" id="nextPageBtn">Next</button>
          </li>
        </ul>
      `;
      document.getElementById("prevPageBtn")?.addEventListener("click", () => {
        if (data.previous) {
          currentPage -= 1;
          loadJobs();
        }
      });
      document.getElementById("nextPageBtn")?.addEventListener("click", () => {
        if (data.next) {
          currentPage += 1;
          loadJobs();
        }
      });
    }
  } catch (err) {
    jobsGrid.innerHTML = `
      <div class="col-12">
        <div class="alert alert-warning">
          Could not load jobs from backend API (<code>${escapeHtml(err.message)}</code>). Make sure Django is running on port 8000.
        </div>
      </div>
    `;
  }
}

async function initJobDetail() {
  const container = document.getElementById("jobDetailContainer");
  const jobId = new URLSearchParams(window.location.search).get("id");

  if (!jobId) {
    container.innerHTML = `<div class="alert alert-danger">Missing job ID. <a href="jobs.html">Back to Job Board</a></div>`;
    return;
  }

  try {
    const job = await api.get(`/jobs/${jobId}/`);
    const skills = (job.job_skills || [])
      .map(
        (js) =>
          `<span class="badge rounded-pill bg-primary bg-opacity-10 text-primary px-3 py-2 fw-normal">${escapeHtml(js.skill_name)}</span>`
      )
      .join("");

    container.innerHTML = `
      <nav aria-label="breadcrumb" class="mb-3">
        <ol class="breadcrumb">
          <li class="breadcrumb-item"><a href="jobs.html">Job Board</a></li>
          <li class="breadcrumb-item active">${escapeHtml(job.title)}</li>
        </ol>
      </nav>
      <div class="row g-4">
        <div class="col-lg-8">
          <div class="card border-0 shadow-sm">
            <div class="card-body p-4">
              <div class="d-flex justify-content-between align-items-start mb-3">
                <div>
                  <h1 class="h3 mb-1">${escapeHtml(job.title)}</h1>
                  <p class="text-primary fw-semibold mb-0">${escapeHtml(job.company?.company_name || "")}</p>
                </div>
                <span class="badge bg-success text-capitalize">${escapeHtml(job.status)}</span>
              </div>
              <div class="d-flex flex-wrap gap-3 text-muted small mb-4 pb-3 border-bottom">
                ${job.location ? `<span><i class="bi bi-geo-alt me-1"></i>${escapeHtml(job.location)}</span>` : ""}
                <span class="text-capitalize"><i class="bi bi-briefcase me-1"></i>${escapeHtml(job.job_type)}</span>
                <span class="text-capitalize"><i class="bi bi-laptop me-1"></i>${escapeHtml(job.work_mode)}</span>
                <span><i class="bi bi-calendar3 me-1"></i>Posted ${new Date(job.posted_date).toLocaleDateString()}</span>
              </div>
              <h2 class="h5 fw-semibold mb-3">Job Description</h2>
              <p class="lh-lg" style="white-space: pre-line;">${escapeHtml(job.description)}</p>
              ${skills ? `<hr class="my-4"><h2 class="h5 fw-semibold mb-3">Required Skills</h2><div class="d-flex flex-wrap gap-2">${skills}</div>` : ""}
            </div>
          </div>
        </div>
        <div class="col-lg-4">
          <div class="card border-0 shadow-sm">
            <div class="card-body p-4 d-grid gap-2">
              ${job.apply_url ? `<a href="${escapeHtml(job.apply_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-lg"><i class="bi bi-box-arrow-up-right me-2"></i>Apply Now</a>` : ""}
              <button id="saveJobBtn" class="btn btn-outline-primary"><i class="bi bi-bookmark me-2"></i>Save Job</button>
              <a href="ai-tools.html?job_id=${job.id}" class="btn btn-outline-success"><i class="bi bi-stars me-2"></i>Check Match Score</a>
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById("saveJobBtn")?.addEventListener("click", async () => {
      if (!api.getToken()) {
        window.location.href = "login.html";
        return;
      }
      try {
        await api.post(`/jobs/${job.id}/save/`);
        showAlert("jobDetailAlert", "Job saved to your bookmarks.", "success");
      } catch (err) {
        showAlert("jobDetailAlert", err.message, "danger");
      }
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
