// =====================================================================
// AnonyFeed — front-end interactivity
// =====================================================================

document.addEventListener("DOMContentLoaded", function () {

  // ---- Mobile nav toggle ----
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", () => navLinks.classList.toggle("open"));
  }

  // ---- Auto-dismiss flash messages after a few seconds ----
  document.querySelectorAll(".flash").forEach((el) => {
    setTimeout(() => { el.style.transition = "opacity .4s"; el.style.opacity = "0"; }, 4000);
  });

  // ---- OTP input: numbers only, auto-focus ----
  const otpInput = document.querySelector(".otp-input");
  if (otpInput) {
    otpInput.focus();
    otpInput.addEventListener("input", () => {
      otpInput.value = otpInput.value.replace(/\D/g, "").slice(0, 6);
    });
  }

  // ---- Feedback textarea character counter ----
  const contentBox = document.getElementById("content");
  const charCount = document.getElementById("charCount");
  if (contentBox && charCount) {
    const update = () => { charCount.textContent = `${contentBox.value.length} characters`; };
    contentBox.addEventListener("input", update);
    update();
  }

  // ---- Category / severity tile selection (adds .active for styling) ----
  document.querySelectorAll(".category-tile, .severity-tile").forEach((tile) => {
    const input = tile.querySelector("input[type=radio]");
    if (!input) return;
    input.addEventListener("change", () => {
      tile.closest(input.name === "category" ? ".category-grid" : ".severity-grid")
        .querySelectorAll(".category-tile, .severity-tile")
        .forEach((t) => t.classList.remove("active"));
      tile.classList.add("active");
    });
  });

  // ---- Feed voting (AJAX, no page reload) ----
  document.querySelectorAll(".vote-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const feedbackId = btn.dataset.id;
      const voteType = btn.dataset.vote;

      try {
        const res = await fetch(`/vote/${feedbackId}/${voteType}`, { method: "POST" });
        if (!res.ok) {
          if (res.status === 302 || res.redirected) { window.location.href = "/verify"; return; }
          throw new Error("Vote failed");
        }
        const data = await res.json();

        const card = btn.closest(".feed-card");
        card.querySelector(".yes-count").textContent = data.yes;
        card.querySelector(".no-count").textContent = data.no;

        card.querySelectorAll(".vote-btn").forEach((b) => b.classList.remove("active-yes", "active-no"));
        btn.classList.add(voteType === "yes" ? "active-yes" : "active-no");
      } catch (err) {
        alert("Please verify your university email to vote.");
        window.location.href = "/verify";
      }
    });
  });

  // ---- Admin dashboard: live search + category filter (client-side) ----
  const searchInput = document.getElementById("dashSearch");
  const categorySelect = document.getElementById("dashCategory");
  const rows = document.querySelectorAll(".dash-table tbody tr");

  function applyDashFilter() {
    const term = (searchInput?.value || "").toLowerCase();
    const cat = categorySelect?.value || "all";
    rows.forEach((row) => {
      const text = row.dataset.content.toLowerCase();
      const rowCat = row.dataset.category;
      const matchesText = text.includes(term);
      const matchesCat = cat === "all" || cat === rowCat;
      row.style.display = matchesText && matchesCat ? "" : "none";
    });
  }

  if (searchInput) searchInput.addEventListener("input", applyDashFilter);
  if (categorySelect) categorySelect.addEventListener("change", applyDashFilter);
});
