(function () {
  "use strict";

  const application = document.querySelector("#application");
  const applicationAnchor = document.querySelector("#application-anchor");
  if (application && applicationAnchor) {
    applicationAnchor.replaceWith(application);
  }

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const galleries = Array.from(document.querySelectorAll("[data-gallery]"));

  galleries.forEach((gallery) => {
    const viewport = gallery.querySelector(".concept-gallery__viewport");
    const previous = gallery.querySelector("[data-gallery-previous]");
    const next = gallery.querySelector("[data-gallery-next]");
    if (!viewport || !previous || !next) {
      return;
    }

    function updateControls() {
      const maximum = Math.max(0, viewport.scrollWidth - viewport.clientWidth);
      previous.disabled = viewport.scrollLeft <= 2;
      next.disabled = viewport.scrollLeft >= maximum - 2;
    }

    function move(direction) {
      viewport.scrollBy({
        left: direction * viewport.clientWidth * 0.86,
        behavior: reducedMotion.matches ? "auto" : "smooth",
      });
    }

    previous.addEventListener("click", () => move(-1));
    next.addEventListener("click", () => move(1));
    viewport.addEventListener("scroll", updateControls, { passive: true });
    window.addEventListener("resize", updateControls, { passive: true });
    updateControls();
  });

  const DATA_PATH = "assets/data/sliders.json";
  const cards = Array.from(document.querySelectorAll(".slider-card[data-track]"));

  if (!cards.length) {
    return;
  }

  function valueText(index, total) {
    if (index === 0) {
      return `Least creative, step 1 of ${total}`;
    }
    if (index === total - 1) {
      return `Most creative, step ${total} of ${total}`;
    }
    return `Creativity step ${index + 1} of ${total}`;
  }

  function setProgress(input, index, total) {
    const progress = total > 1 ? (index / (total - 1)) * 100 : 0;
    input.style.setProperty("--slider-progress", `${progress}%`);
  }

  function preloadFrames(track, status) {
    if (status.dataset.preloaded === "true") {
      return;
    }
    status.dataset.preloaded = "true";
    status.textContent = `Loading ${track.label} sequence.`;

    const loads = track.frames.map(
      (source) =>
        new Promise((resolve) => {
          const image = new Image();
          image.onload = resolve;
          image.onerror = resolve;
          image.src = source;
        }),
    );

    Promise.all(loads).then(() => {
      status.textContent = `${track.label} sequence ready.`;
    });
  }

  function initializeCard(card, track, steps) {
    const input = card.querySelector(".creativity-slider");
    const image = card.querySelector(".slider-image");
    const status = card.querySelector(".slider-status");

    if (!input || !image || !status || track.frames.length !== steps) {
      return;
    }

    input.max = String(steps - 1);
    input.value = "0";
    setProgress(input, 0, steps);

    input.addEventListener("input", () => {
      const index = Math.max(0, Math.min(steps - 1, Number(input.value)));
      image.src = track.frames[index];
      image.alt = `${track.label}, creativity step ${index + 1} of ${steps}.`;
      input.setAttribute("aria-valuetext", valueText(index, steps));
      setProgress(input, index, steps);
    });

    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          if (entries.some((entry) => entry.isIntersecting)) {
            preloadFrames(track, status);
            observer.disconnect();
          }
        },
        { rootMargin: "400px" },
      );
      observer.observe(card);
    } else {
      preloadFrames(track, status);
    }
  }

  fetch(DATA_PATH)
    .then((response) => {
      if (!response.ok) {
        throw new Error(`Unable to load slider data: ${response.status}`);
      }
      return response.json();
    })
    .then((data) => {
      const tracks = new Map(data.tracks.map((track) => [track.id, track]));
      cards.forEach((card) => {
        const track = tracks.get(card.dataset.track);
        if (track) {
          initializeCard(card, track, data.steps);
        }
      });
    })
    .catch(() => {
      cards.forEach((card) => {
        const input = card.querySelector(".creativity-slider");
        const status = card.querySelector(".slider-status");
        if (input) {
          input.disabled = true;
        }
        if (status) {
          status.textContent = "Interactive sequence unavailable; the first frame remains visible.";
        }
      });
    });
})();
