document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("#welcome-form");
    const nameInput = document.querySelector("#shopper-name");
    const greeting = document.querySelector("#account-greeting");
    const searchForm = document.querySelector("#search-form");
    const searchInput = document.querySelector("#shoe-search");
    const categoryFilter = document.querySelector("#category-filter");
    const eraFilter = document.querySelector("#era-filter");
    const productCards = [...document.querySelectorAll(".product-card")];
    const emptyState = document.querySelector("#empty-state");
    const toast = document.querySelector("#toast");
    let toastTimer;
    let searchLogTimer;

    function showToast(message) {
        toast.textContent = message;
        toast.classList.add("is-visible");
        window.clearTimeout(toastTimer);
        toastTimer = window.setTimeout(() => {
            toast.classList.remove("is-visible");
        }, 2400);
    }

    function filterProducts() {
        const query = searchInput.value.trim().toLowerCase();
        const category = categoryFilter.value;
        const era = eraFilter.value;
        let visibleCount = 0;

        productCards.forEach((card) => {
            const matchesQuery = `${card.dataset.name} ${card.dataset.brand}`
                .toLowerCase()
                .includes(query);
            const matchesCategory =
                category === "all" || card.dataset.category === category;
            const releaseYear = Number(card.dataset.releaseYear);
            const productEra = Number.isFinite(releaseYear) && releaseYear > 0
                ? releaseYear < 1980
                    ? "pre-1980"
                    : `${Math.floor(releaseYear / 10) * 10}s`
                : "unknown";
            const matchesEra = era === "all" || productEra === era;
            const isVisible = matchesQuery && matchesCategory && matchesEra;

            card.hidden = !isVisible;
            visibleCount += Number(isVisible);
        });

        emptyState.hidden = visibleCount > 0;
    }

    function logSearchActivity() {
        const csrfToken = searchForm.querySelector('input[name="csrf_token"]').value;
        const body = new URLSearchParams({
            csrf_token: csrfToken,
            query: searchInput.value,
            category: categoryFilter.value,
            era: eraFilter.value,
        });

        fetch(searchForm.action, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body,
            keepalive: true,
        }).then((response) => {
            if (!response.ok) {
                throw new Error(
                    `Activity log request failed: HTTP ${response.status}`,
                );
            }
        }).catch((error) => {
            console.error("Could not log search activity.", error);
        });
    }

    function scheduleSearchLog() {
        window.clearTimeout(searchLogTimer);
        searchLogTimer = window.setTimeout(logSearchActivity, 500);
    }

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        const name = nameInput.value.trim();

        if (!name) {
            nameInput.focus();
            return;
        }

        greeting.textContent = `Hey, ${name}!`;
        showToast(`Welcome in, ${name}. Your shoe daydream starts now.`);
        document.querySelector("#featured").scrollIntoView({ behavior: "smooth" });
    });

    searchForm.addEventListener("submit", (event) => {
        event.preventDefault();
        filterProducts();
        window.clearTimeout(searchLogTimer);
        logSearchActivity();
        document.querySelector("#featured").scrollIntoView({ behavior: "smooth" });
    });

    searchInput.addEventListener("input", () => {
        filterProducts();
        scheduleSearchLog();
    });
    categoryFilter.addEventListener("change", () => {
        filterProducts();
        scheduleSearchLog();
    });
    eraFilter.addEventListener("change", () => {
        filterProducts();
        scheduleSearchLog();
    });

    document.querySelectorAll("[data-nav-filter]").forEach((link) => {
        link.addEventListener("click", () => {
            categoryFilter.value = link.dataset.navFilter;
            filterProducts();
            scheduleSearchLog();
        });
    });

});
