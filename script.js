async function loadResults() {

    const response =
        await fetch("results.json")

    const data =
        await response.json()

    const container =
        document.getElementById("results")

    data.forEach(item => {

        const level =
            item.score >= 10
            ? "HIGH"
            : "MEDIUM"

        let color = "medium"

if (item.severity === "CRITICAL")
    color = "high"

if (item.severity === "HIGH")
    color = "high"

        container.innerHTML += `

            <div class="card">

                <div class="top">

                    <h3>${item.title}</h3>

                    <span class="${color}">
                        ${level}
                    </span>

                </div>

                <p>
                    <b>Domain:</b>
                    ${item.domain}
                </p>

                <p>
                    <b>Score:</b>
                    ${item.score}
                </p>

                <a href="${item.link}" target="_blank">

                    Open Result

                </a>

            </div>

        `
    })
}

loadResults()
setInterval(loadResults, 10000)