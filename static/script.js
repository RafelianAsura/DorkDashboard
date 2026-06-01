document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("searchInput");
    const cards = Array.from(document.querySelectorAll(".result-card"));
    const emptyState = document.getElementById("emptyState");
    const resultCount = document.getElementById("resultCount");
    const totalCount = cards.length;

    const updateCount = (visibleCount, query) => {
        if (!resultCount) return;
        if (query) {
            resultCount.textContent = `Showing ${visibleCount} of ${totalCount} findings for "${query}"`;
        } else {
            resultCount.textContent = `Showing ${totalCount} findings`;
        }
    };

    const filterResults = (query) => {
        const normalizedQuery = query.toLowerCase().trim();
        let visibleCount = 0;

        cards.forEach((card) => {
            const haystack = (card.dataset.search || "").toLowerCase();
            const isVisible = haystack.includes(normalizedQuery);
            card.style.display = isVisible ? "grid" : "none";
            if (isVisible) visibleCount += 1;
        });

        if (emptyState) {
            emptyState.style.display = visibleCount === 0 ? "block" : "none";
        }

        updateCount(visibleCount, query);
    };

    if (searchInput) {
        searchInput.addEventListener("input", (event) => {
            filterResults(event.target.value);
        });
    }

    updateCount(totalCount, "");
});
