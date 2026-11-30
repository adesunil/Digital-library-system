/* ==========================================================================
   Digital Public Library and Book Exchange System - Interactive JS
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Page Progress Bar & Preloader Dismissal
  const progressBar = document.getElementById("page-progress-bar");
  const preloader = document.getElementById("preloader");

  if (progressBar) {
    progressBar.style.width = "75%";
    window.addEventListener("load", () => {
      progressBar.style.width = "100%";
      setTimeout(() => {
        progressBar.style.opacity = "0";
      }, 280);
    });
  }

  if (preloader) {
    const hidePreloader = () => preloader.classList.add("hidden");
    if (sessionStorage.getItem("dplbes_preloaded")) {
      setTimeout(hidePreloader, 180);
    } else {
      sessionStorage.setItem("dplbes_preloaded", "1");
      setTimeout(hidePreloader, 650);
    }
    window.addEventListener("load", () => setTimeout(hidePreloader, 350));
  }

  // Show progress bar on link navigation
  document.querySelectorAll("a[href^='/']").forEach((link) => {
    link.addEventListener("click", (e) => {
      if (link.target === "_blank" || e.ctrlKey || e.metaKey) return;
      if (progressBar) {
        progressBar.style.opacity = "1";
        progressBar.style.width = "45%";
      }
    });
  });

  // 2. Scroll Reveal Animations (IntersectionObserver)
  const revealItems = document.querySelectorAll(".reveal-up");
  if ("IntersectionObserver" in window && !prefersReducedMotion) {
    const observer = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -30px 0px" }
    );
    revealItems.forEach((el) => observer.observe(el));
  } else {
    revealItems.forEach((el) => el.classList.add("revealed"));
  }

  // 3. Animated Statistics Counters
  const counters = document.querySelectorAll("[data-counter]");
  const animateCounter = (el) => {
    const target = parseInt(el.getAttribute("data-counter"), 10) || 0;
    if (prefersReducedMotion || target === 0) {
      el.textContent = target.toLocaleString();
      return;
    }
    const duration = 1100;
    const start = performance.now();
    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.floor(eased * target).toLocaleString();
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        el.textContent = target.toLocaleString();
      }
    };
    requestAnimationFrame(tick);
  };

  if ("IntersectionObserver" in window && counters.length) {
    const counterObs = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            animateCounter(entry.target);
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.35 }
    );
    counters.forEach((c) => counterObs.observe(c));
  } else {
    counters.forEach(animateCounter);
  }

  // 4. 3D Book Card Tilt Effect (Desktop pointers only)
  const isTouchDevice = window.matchMedia("(pointer: coarse)").matches;
  if (!isTouchDevice && !prefersReducedMotion) {
    document.querySelectorAll(".book-card-3d").forEach((card) => {
      card.addEventListener("mousemove", (e) => {
        const rect = card.getBoundingClientRect();
        const x = (e.clientX - rect.left) / rect.width - 0.5;
        const y = (e.clientY - rect.top) / rect.height - 0.5;
        card.style.transform = `perspective(900px) rotateY(${x * 9}deg) rotateX(${-y * 9}deg) translateY(-6px)`;
      });
      card.addEventListener("mouseleave", () => {
        card.style.transform = "";
      });
    });
  }

  // 5. Skeleton Loader Transition on Catalog Filter Submit
  const filterForm = document.getElementById("catalog-filter-form");
  const bookGrid = document.getElementById("book-catalog-grid");
  const skeletonGrid = document.getElementById("book-skeleton-grid");
  if (filterForm && bookGrid && skeletonGrid) {
    filterForm.addEventListener("submit", () => {
      bookGrid.classList.add("d-none");
      skeletonGrid.classList.remove("d-none");
    });
  }

  // 6. Auto-initialize & show Bootstrap Toasts
  document.querySelectorAll(".toast-library").forEach((toastEl) => {
    if (window.bootstrap && bootstrap.Toast) {
      const toast = new bootstrap.Toast(toastEl, { delay: 5000 });
      toast.show();
    }
  });
});
