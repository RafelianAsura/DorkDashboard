document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("searchInput");
    const cards = document.querySelectorAll(".result-card");
    const emptyState = document.querySelector(".empty-state");

    if (searchInput) {
        searchInput.addEventListener("input", (event) => {
            const query = event.target.value.toLowerCase().trim();
            let visibleCount = 0;

            cards.forEach((card) => {
                const haystack = (card.dataset.search || "").toLowerCase();
                const shouldShow = haystack.includes(query);
                card.style.display = shouldShow ? "flex" : "none";

                if (shouldShow) {
                    visibleCount += 1;
                }
            });

            if (emptyState) {
                emptyState.style.display = visibleCount === 0 ? "block" : "none";
            }
        });
    }
});
