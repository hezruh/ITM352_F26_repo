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
        document.querySelector("#featured").scrollIntoView({ behavior: "smooth" });
    });

    searchInput.addEventListener("input", filterProducts);
    categoryFilter.addEventListener("change", filterProducts);
    eraFilter.addEventListener("change", filterProducts);

    document.querySelectorAll("[data-nav-filter]").forEach((link) => {
        link.addEventListener("click", () => {
            categoryFilter.value = link.dataset.navFilter;
            filterProducts();
        });
    });

});
