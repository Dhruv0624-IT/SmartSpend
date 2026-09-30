// ==================================================
// SMARTSPEND FORECASTS
// ==================================================


// ==================================================
// API CONFIGURATION
// ==================================================

const API_URL = "http://127.0.0.1:8000";

const token =
    localStorage.getItem("smartspend_token");


// ==================================================
// GLOBAL VARIABLES
// ==================================================

let forecasts = [];

let categories = [];

let editingForecastId = null;

let forecastChart = null;

// Latest model comparison returned by ML endpoint
let latestModelComparison = {};

// Model comparison storage key
const MODEL_COMPARISON_STORAGE_KEY =
    "smartspend_model_comparison";


// ==================================================
// AUTHENTICATION
// ==================================================

if (!token) {

    window.location.href = "login.html";

}


// ==================================================
// API REQUEST HELPER
// ==================================================

async function apiRequest(
    endpoint,
    options = {}
) {

    const response =
        await fetch(
            `${API_URL}${endpoint}`,
            {
                ...options,

                headers: {

                    "Content-Type":
                        "application/json",

                    "Authorization":
                        `Bearer ${token}`,

                    ...(options.headers || {})

                }

            }
        );


    // ==================================================
    // UNAUTHORIZED
    // ==================================================

    if (response.status === 401) {

        localStorage.removeItem(
            "smartspend_token"
        );

        window.location.href =
            "login.html";

        return null;

    }


    // ==================================================
    // API ERROR
    // ==================================================

    if (!response.ok) {

        const errorText =
            await response.text();

        console.error(
            `API Error ${response.status}:`,
            errorText
        );

        let errorMessage =
            `Request failed: ${response.status}`;

        try {

            const errorData =
                JSON.parse(errorText);

            if (errorData.detail) {

                errorMessage =
                    errorData.detail;

            }

        } catch (parseError) {

            if (errorText) {

                errorMessage =
                    errorText;

            }

        }

        throw new Error(
            errorMessage
        );

    }


    // ==================================================
    // SUCCESS RESPONSE
    // ==================================================

    return await response.json();

}


// ==================================================
// CURRENCY FORMAT
// ==================================================

function formatCurrency(value) {

    return new Intl.NumberFormat(
        "en-IN",
        {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0
        }
    ).format(
        Number(value || 0)
    );

}


// ==================================================
// LOAD CATEGORIES
// ==================================================

async function loadCategories() {

    try {

        const data =
            await apiRequest(
                "/categories/"
            );

        if (!data) {

            return;

        }

        categories = data;

        const select =
            document.getElementById(
                "forecastCategory"
            );

        if (!select) {

            return;

        }

        select.innerHTML = `
            <option value="">
                Overall / No Category
            </option>
        `;

        categories.forEach(
            category => {

                const option =
                    document.createElement(
                        "option"
                    );

                option.value =
                    category.id;

                option.textContent =
                    category.name;

                select.appendChild(
                    option
                );

            }
        );

    } catch (error) {

        console.error(
            "Category loading error:",
            error
        );

    }

}


// ==================================================
// GET CATEGORY NAME
// ==================================================

function getCategoryName(
    categoryId
) {

    if (!categoryId) {

        return "Overall";

    }

    const category =
        categories.find(
            item =>
                Number(item.id) ===
                Number(categoryId)
        );

    return category
        ? category.name
        : "Unknown";

}


// ==================================================
// CLEAR MODEL COMPARISON
// ==================================================

function clearModelComparison() {

    latestModelComparison = {};

    try {

        localStorage.removeItem(
            MODEL_COMPARISON_STORAGE_KEY
        );

    } catch (error) {

        console.error(
            "Unable to clear model comparison:",
            error
        );

    }

}


// ==================================================
// SAVE MODEL COMPARISON
// ==================================================

function saveModelComparison(
    comparison,
    forecastId
) {

    if (
        !comparison ||
        typeof comparison !== "object"
    ) {

        return;

    }

    if (!forecastId) {

        console.warn(
            "Cannot save model comparison without forecast ID."
        );

        return;

    }

    latestModelComparison =
        comparison;

    const storageData = {

        forecast_id:
            Number(forecastId),

        comparison:
            comparison

    };

    try {

        localStorage.setItem(
            MODEL_COMPARISON_STORAGE_KEY,
            JSON.stringify(storageData)
        );

    } catch (error) {

        console.error(
            "Unable to save model comparison:",
            error
        );

    }

}


// ==================================================
// LOAD STORED MODEL COMPARISON
// ==================================================

function loadStoredModelComparison() {

    try {

        const stored =
            localStorage.getItem(
                MODEL_COMPARISON_STORAGE_KEY
            );

        if (!stored) {

            latestModelComparison = {};

            renderModelComparison();

            return;

        }

        const parsed =
            JSON.parse(stored);


        // --------------------------------------------------
        // New storage format:
        //
        // {
        //     forecast_id: 12,
        //     comparison: {...}
        // }
        // --------------------------------------------------

        if (
            !parsed ||
            typeof parsed !== "object" ||
            !parsed.forecast_id ||
            !parsed.comparison
        ) {

            console.warn(
                "Old model comparison data found. Clearing it."
            );

            clearModelComparison();

            renderModelComparison();

            return;

        }


        // --------------------------------------------------
        // Need forecast records before validating comparison
        // --------------------------------------------------

        if (!forecasts.length) {

            latestModelComparison = {};

            renderModelComparison();

            return;

        }


        // --------------------------------------------------
        // Find newest forecast
        // --------------------------------------------------

        const latestForecast =
            [...forecasts].sort(
                (a, b) =>
                    new Date(b.created_at) -
                    new Date(a.created_at)
            )[0];


        // --------------------------------------------------
        // Only use comparison belonging to newest forecast
        // --------------------------------------------------

        if (
            Number(parsed.forecast_id) !==
            Number(latestForecast.id)
        ) {

            console.warn(
                "Stored model comparison belongs to an older forecast. Clearing it."
            );

            clearModelComparison();

            renderModelComparison();

            return;

        }


        latestModelComparison =
            parsed.comparison;

        renderModelComparison();

    } catch (error) {

        console.error(
            "Unable to load stored model comparison:",
            error
        );

        clearModelComparison();

        renderModelComparison();

    }

}


// ==================================================
// RENDER MODEL COMPARISON
// ==================================================

function renderModelComparison() {

    const emptyMessage =
        document.getElementById(
            "modelComparisonEmpty"
        );

    const content =
        document.getElementById(
            "modelComparisonContent"
        );

    const tbody =
        document.getElementById(
            "model-comparison-body"
        );

    const selectedBadge =
        document.getElementById(
            "selectedModelBadge"
        );


    if (
        !emptyMessage ||
        !content ||
        !tbody
    ) {

        return;

    }


    const comparison =
        latestModelComparison;


    if (
        !comparison ||
        Object.keys(comparison).length === 0
    ) {

        emptyMessage.style.display =
            "block";

        content.style.display =
            "none";

        if (selectedBadge) {

            selectedBadge.style.display =
                "none";

        }

        return;

    }


    emptyMessage.style.display =
        "none";

    content.style.display =
        "block";


    // ==================================================
    // FIND BEST MODEL
    // ==================================================

    let bestModel = null;

    let bestRMSE = Infinity;


    Object.entries(
        comparison
    ).forEach(
        ([modelName, metrics]) => {

            const rmse =
                Number(
                    metrics?.rmse
                );

            if (
                Number.isFinite(rmse) &&
                rmse < bestRMSE
            ) {

                bestRMSE =
                    rmse;

                bestModel =
                    modelName;

            }

        }
    );


    // ==================================================
    // SELECTED MODEL BADGE
    // ==================================================

    if (
        selectedBadge &&
        bestModel
    ) {

        selectedBadge.style.display =
            "inline-block";

        selectedBadge.textContent =
            `Selected Model: ${bestModel}`;

    }


    // ==================================================
    // MODEL TABLE
    // ==================================================

    const modelEntries =
        Object.entries(
            comparison
        );


    tbody.innerHTML =
        modelEntries
            .map(
                ([modelName, metrics]) => {

                    const mae =
                        Number(
                            metrics?.mae
                        );

                    const rmse =
                        Number(
                            metrics?.rmse
                        );

                    const isSelected =
                        modelName === bestModel;


                    const maeDisplay =
                        Number.isFinite(mae)
                            ? formatCurrency(mae)
                            : "—";


                    const rmseDisplay =
                        Number.isFinite(rmse)
                            ? formatCurrency(rmse)
                            : "—";


                    const status =
                        isSelected
                            ? `
                                <span
                                    style="
                                        display:inline-block;
                                        padding:5px 10px;
                                        border-radius:14px;
                                        font-size:12px;
                                        font-weight:600;
                                    "
                                >
                                    Selected
                                </span>
                            `
                            : `
                                <span
                                    style="
                                        font-size:13px;
                                    "
                                >
                                    Compared
                                </span>
                            `;


                    return `

                        <tr>

                            <td>

                                <strong>
                                    ${modelName}
                                </strong>

                            </td>

                            <td>
                                ${maeDisplay}
                            </td>

                            <td>
                                ${rmseDisplay}
                            </td>

                            <td>
                                ${status}
                            </td>

                        </tr>

                    `;

                }
            )
            .join("");

}


// ==================================================
// LOAD FORECASTS
// ==================================================

async function loadForecasts() {

    try {

        const data =
            await apiRequest(
                "/forecasts/"
            );

        if (!data) {

            return;

        }

        forecasts = data;

        console.log(
            "Forecast data:",
            forecasts
        );


        updateForecastSummary();

        renderForecastTable();

        renderForecastChart();


    } catch (error) {

        console.error(
            "Forecast loading error:",
            error
        );


        const tbody =
            document.getElementById(
                "forecast-table-body"
            );


        if (tbody) {

            tbody.innerHTML = `

                <tr>

                    <td
                        colspan="8"
                        class="table-empty"
                    >

                        Unable to load forecasts.

                    </td>

                </tr>

            `;

        }

    }

}


// ==================================================
// UPDATE FORECAST SUMMARY
// ==================================================

function updateForecastSummary() {

    if (!forecasts.length) {

        document.getElementById(
            "forecast-total"
        ).textContent =
            formatCurrency(0);


        document.getElementById(
            "forecast-average"
        ).textContent =
            formatCurrency(0);


        document.getElementById(
            "forecast-count"
        ).textContent =
            "0";


        document.getElementById(
            "forecast-model"
        ).textContent =
            "—";


        return;

    }


    const total =
        forecasts.reduce(
            (
                sum,
                forecast
            ) =>
                sum +
                Number(
                    forecast.predicted_amount || 0
                ),
            0
        );


    const average =
        total / forecasts.length;


    const latestForecast =
        [...forecasts].sort(
            (a, b) =>
                new Date(b.created_at) -
                new Date(a.created_at)
        )[0];


    document.getElementById(
        "forecast-total"
    ).textContent =
        formatCurrency(total);


    document.getElementById(
        "forecast-average"
    ).textContent =
        formatCurrency(average);


    document.getElementById(
        "forecast-count"
    ).textContent =
        forecasts.length;


    document.getElementById(
        "forecast-model"
    ).textContent =
        latestForecast.model_name ||
        "—";

}


// ==================================================
// RENDER FORECAST TABLE
// ==================================================

function renderForecastTable() {

    const tbody =
        document.getElementById(
            "forecast-table-body"
        );


    if (!tbody) {

        return;

    }


    const table =
        tbody.closest("table");


    if (table) {

        const thead =
            table.querySelector("thead");


        if (thead) {

            thead.innerHTML = `

                <tr>

                    <th>Date</th>

                    <th>Category</th>

                    <th>Predicted Amount</th>

                    <th>Model</th>

                    <th>Validation Score</th>

                    <th>MAE</th>

                    <th>RMSE</th>

                    <th>Actions</th>

                </tr>

            `;

        }

    }


    if (!forecasts.length) {

        tbody.innerHTML = `

            <tr>

                <td
                    colspan="8"
                    class="table-empty"
                >

                    No forecasts available yet.

                </td>

            </tr>

        `;

        return;

    }


    const sortedForecasts =
        [...forecasts].sort(
            (a, b) =>
                new Date(b.created_at) -
                new Date(a.created_at)
        );


    tbody.innerHTML =
        sortedForecasts
            .map(
                forecast => {

                    const date =
                        new Date(
                            forecast.forecast_date
                        );


                    const formattedDate =
                        date.toLocaleDateString(
                            "en-IN",
                            {
                                day: "2-digit",
                                month: "short",
                                year: "numeric"
                            }
                        );


                    // Validation score is derived from
                    // model validation R².
                    // It is NOT prediction accuracy.

                    const validationScore =
                        forecast.confidence_score !== null &&
                        forecast.confidence_score !== undefined

                            ? `${Number(
                                forecast.confidence_score
                            ).toFixed(1)}%`

                            : "—";


                    const mae =
                        forecast.mae !== null &&
                        forecast.mae !== undefined

                            ? formatCurrency(
                                forecast.mae
                            )

                            : "—";


                    const rmse =
                        forecast.rmse !== null &&
                        forecast.rmse !== undefined

                            ? formatCurrency(
                                forecast.rmse
                            )

                            : "—";


                    return `

                        <tr>

                            <td>
                                ${formattedDate}
                            </td>


                            <td>
                                ${getCategoryName(
                                    forecast.category_id
                                )}
                            </td>


                            <td>

                                <strong>
                                    ${formatCurrency(
                                        forecast.predicted_amount
                                    )}
                                </strong>

                            </td>


                            <td>
                                ${forecast.model_name || "—"}
                            </td>


                            <td>
                                ${validationScore}
                            </td>


                            <td>
                                ${mae}
                            </td>


                            <td>
                                ${rmse}
                            </td>


                            <td>

                                <div
                                    class="forecast-actions"
                                >

                                    <button
                                        class="forecast-edit-button"
                                        onclick="editForecast(
                                            ${forecast.id}
                                        )"
                                    >

                                        Edit

                                    </button>


                                    <button
                                        class="forecast-delete-button"
                                        onclick="deleteForecast(
                                            ${forecast.id}
                                        )"
                                    >

                                        Delete

                                    </button>

                                </div>

                            </td>

                        </tr>

                    `;

                }
            )
            .join("");

}


// ==================================================
// FORECAST CHART
// ==================================================

function renderForecastChart() {

    const canvas =
        document.getElementById(
            "forecastChart"
        );


    if (!canvas) {

        return;

    }


    if (forecastChart) {

        forecastChart.destroy();

        forecastChart = null;

    }


    if (!forecasts.length) {

        return;

    }


    const sortedForecasts =
        [...forecasts].sort(
            (a, b) =>
                new Date(a.forecast_date) -
                new Date(b.forecast_date)
        );


    const labels =
        sortedForecasts.map(
            forecast => {

                const date =
                    new Date(
                        forecast.forecast_date
                    );

                return date.toLocaleDateString(
                    "en-IN",
                    {
                        day: "2-digit",
                        month: "short"
                    }
                );

            }
        );


    const values =
        sortedForecasts.map(
            forecast =>
                Number(
                    forecast.predicted_amount || 0
                )
        );


    const ctx =
        canvas.getContext("2d");


    forecastChart =
        new Chart(
            ctx,
            {

                type: "line",

                data: {

                    labels: labels,

                    datasets: [{

                        label:
                            "Predicted Expense",

                        data: values,

                        tension: 0.3,

                        fill: false,

                        pointRadius: 5,

                        pointHoverRadius: 7

                    }]

                },


                options: {

                    responsive: true,

                    maintainAspectRatio: false,


                    scales: {

                        y: {

                            beginAtZero: true,

                            ticks: {

                                callback:
                                    function(value) {

                                        return "₹" +
                                            Number(
                                                value
                                            )
                                            .toLocaleString(
                                                "en-IN"
                                            );

                                    }

                            }

                        }

                    },


                    plugins: {

                        tooltip: {

                            callbacks: {

                                label:
                                    function(context) {

                                        return (
                                            "Predicted: " +
                                            formatCurrency(
                                                context.raw
                                            )
                                        );

                                    }

                            }

                        }

                    }

                }

            }
        );

}


// ==================================================
// OPEN ADD FORECAST MODAL
// ==================================================

function openForecastModal() {

    editingForecastId = null;


    document.getElementById(
        "forecast-modal-title"
    ).textContent =
        "Add Forecast";


    document.getElementById(
        "forecastForm"
    ).reset();


    document.getElementById(
        "forecastMessage"
    ).textContent = "";


    document.getElementById(
        "forecastModal"
    ).classList.add("show");

}


// ==================================================
// CLOSE FORECAST MODAL
// ==================================================

function closeForecastModal() {

    const modal =
        document.getElementById(
            "forecastModal"
        );

    if (modal) {

        modal.classList.remove("show");

    }

    editingForecastId = null;

}


// ==================================================
// EDIT FORECAST
// ==================================================

async function editForecast(id) {

    try {

        const forecast =
            await apiRequest(
                `/forecasts/${id}`
            );


        if (!forecast) {

            return;

        }


        editingForecastId = id;


        document.getElementById(
            "forecast-modal-title"
        ).textContent =
            "Edit Forecast";


        document.getElementById(
            "forecastCategory"
        ).value =
            forecast.category_id || "";


        document.getElementById(
            "forecastDate"
        ).value =
            forecast.forecast_date
                .substring(0, 10);


        document.getElementById(
            "forecastAmount"
        ).value =
            forecast.predicted_amount;


        document.getElementById(
            "forecastModel"
        ).value =
            forecast.model_name;


        document.getElementById(
            "forecastConfidence"
        ).value =
            forecast.confidence_score ?? "";


        document.getElementById(
            "forecastMessage"
        ).textContent = "";


        document.getElementById(
            "forecastModal"
        ).classList.add("show");


    } catch (error) {

        console.error(
            "Edit forecast error:",
            error
        );


        alert(
            "Unable to load forecast."
        );

    }

}


// ==================================================
// SAVE FORECAST
// ==================================================

document.addEventListener(
    "DOMContentLoaded",
    function() {

        const forecastForm =
            document.getElementById(
                "forecastForm"
            );


        if (!forecastForm) {

            return;

        }


        forecastForm.addEventListener(
            "submit",
            async function(event) {

                event.preventDefault();


                const message =
                    document.getElementById(
                        "forecastMessage"
                    );


                const categoryValue =
                    document.getElementById(
                        "forecastCategory"
                    ).value;


                const forecastDate =
                    document.getElementById(
                        "forecastDate"
                    ).value;


                const predictedAmount =
                    Number(
                        document.getElementById(
                            "forecastAmount"
                        ).value
                    );


                const modelName =
                    document.getElementById(
                        "forecastModel"
                    ).value.trim();


                const confidenceValue =
                    document.getElementById(
                        "forecastConfidence"
                    ).value;


                if (!forecastDate) {

                    message.textContent =
                        "Please select a forecast date.";

                    return;

                }


                if (
                    !predictedAmount ||
                    predictedAmount <= 0
                ) {

                    message.textContent =
                        "Please enter a valid predicted amount.";

                    return;

                }


                if (!modelName) {

                    message.textContent =
                        "Please enter the model name.";

                    return;

                }


                const payload = {

                    category_id:
                        categoryValue
                            ? Number(categoryValue)
                            : null,

                    forecast_date:
                        `${forecastDate}T00:00:00`,

                    predicted_amount:
                        predictedAmount,

                    model_name:
                        modelName,

                    confidence_score:
                        confidenceValue !== ""
                            ? Number(confidenceValue)
                            : null

                };


                try {

                    message.textContent =
                        "Saving...";


                    if (editingForecastId) {

                        await apiRequest(
                            `/forecasts/${editingForecastId}`,
                            {

                                method: "PUT",

                                body:
                                    JSON.stringify(
                                        payload
                                    )

                            }
                        );

                    } else {

                        await apiRequest(
                            "/forecasts/",
                            {

                                method: "POST",

                                body:
                                    JSON.stringify(
                                        payload
                                    )

                            }
                        );

                    }


                    closeForecastModal();

                    await loadForecasts();


                } catch (error) {

                    console.error(
                        "Save forecast error:",
                        error
                    );


                    message.textContent =
                        error.message ||
                        "Unable to save forecast.";

                }

            }
        );

    }
);


// ==================================================
// DELETE FORECAST
// ==================================================

async function deleteForecast(id) {

    const confirmed =
        confirm(
            "Are you sure you want to delete this forecast?"
        );


    if (!confirmed) {

        return;

    }


    try {

        await apiRequest(
            `/forecasts/${id}`,
            {
                method: "DELETE"
            }
        );


        // If the deleted forecast was the one
        // connected to the comparison, clear it.

        try {

            const stored =
                localStorage.getItem(
                    MODEL_COMPARISON_STORAGE_KEY
                );

            if (stored) {

                const parsed =
                    JSON.parse(stored);

                if (
                    Number(parsed.forecast_id) ===
                    Number(id)
                ) {

                    clearModelComparison();

                }

            }

        } catch (error) {

            console.error(
                "Comparison cleanup error:",
                error
            );

        }


        await loadForecasts();

        loadStoredModelComparison();


    } catch (error) {

        console.error(
            "Delete forecast error:",
            error
        );


        alert(
            error.message ||
            "Unable to delete forecast."
        );

    }

}


// ==================================================
// LOGOUT
// ==================================================

function logout() {

    localStorage.removeItem(
        "smartspend_token"
    );

    sessionStorage.clear();

    window.location.href =
        "login.html";

}


// ==================================================
// CLOSE MODAL WHEN CLICKING OUTSIDE
// ==================================================

document.addEventListener(
    "DOMContentLoaded",
    function() {

        const modal =
            document.getElementById(
                "forecastModal"
            );


        if (!modal) {

            return;

        }


        modal.addEventListener(
            "click",
            function(event) {

                if (
                    event.target === this
                ) {

                    closeForecastModal();

                }

            }
        );

    }
);


// ==================================================
// GENERATE ML FORECAST
// ==================================================

async function generateMLForecast() {

    console.log(
        "Generate ML Forecast button clicked"
    );


    const button =
        document.getElementById(
            "generateMLForecastButton"
        );


    if (!button) {

        console.error(
            "Generate ML Forecast button not found"
        );

        return;

    }


    const originalText =
        button.innerHTML;


    try {

        // --------------------------------------------------
        // Disable button
        // --------------------------------------------------

        button.disabled = true;

        button.innerHTML =
            "⏳ Generating...";


        console.log(
            "Calling POST /forecasts/generate"
        );


        // --------------------------------------------------
        // Call FastAPI ML endpoint
        // --------------------------------------------------

        const result =
            await apiRequest(
                "/forecasts/generate",
                {
                    method: "POST"
                }
            );


        console.log(
            "ML forecast API response:",
            result
        );


        if (!result) {

            return;

        }


        // --------------------------------------------------
        // API RESPONSE
        // --------------------------------------------------

        const forecast =
            result.forecast;


        if (!forecast) {

            throw new Error(
                "Forecast was generated but no forecast data was returned."
            );

        }


        // ==================================================
// DISPLAY LATEST MODEL COMPARISON
// ==================================================

if (
    result.model_comparison &&
    typeof result.model_comparison === "object"
) {

    // Use the latest API response directly.
    // This prevents stale localStorage data from
    // interfering with the current ML result.

    latestModelComparison =
        result.model_comparison;

    renderModelComparison();

} else {

    latestModelComparison = {};

    renderModelComparison();

}


// ==================================================
// REFRESH FORECAST LIST
// ==================================================

await loadForecasts();


// Render comparison again after forecast refresh
renderModelComparison();
        // --------------------------------------------------
        // SHOW RESULT
        // --------------------------------------------------

        alert(

            "ML Forecast Generated Successfully!\n\n" +

            "Predicted Amount: " +

            formatCurrency(
                forecast.predicted_amount
            ) +

            "\n" +

            "Forecast Date: " +

            new Date(
                forecast.forecast_date
            ).toLocaleDateString(
                "en-IN"
            ) +

            "\n" +

            "Model: " +

            forecast.model_name +

            "\n" +

            "Validation Score: " +

            Number(
                forecast.confidence_score || 0
            ).toFixed(2) +

            "%\n\n" +

            "MAE: " +

            formatCurrency(
                forecast.mae
            ) +

            "\n" +

            "RMSE: " +

            formatCurrency(
                forecast.rmse
            )

        );


    } catch (error) {

        console.error(
            "ML forecast generation failed:",
            error
        );


        alert(

            "ML Forecast Failed!\n\n" +

            error.message

        );


    } finally {

        // --------------------------------------------------
        // Restore button
        // --------------------------------------------------

        button.disabled = false;

        button.innerHTML =
            originalText;

    }

}


// ==================================================
// INITIALIZE FORECAST PAGE
// ==================================================

document.addEventListener(
    "DOMContentLoaded",
    async function() {

        console.log(
            "Forecast page initialized"
        );


        // --------------------------------------------------
        // Connect ML button
        // --------------------------------------------------

        const generateButton =
            document.getElementById(
                "generateMLForecastButton"
            );


        if (generateButton) {

            generateButton.addEventListener(
                "click",
                generateMLForecast
            );


            console.log(
                "ML Forecast button connected"
            );

        } else {

            console.error(
                "ML Forecast button NOT found"
            );

        }


        // --------------------------------------------------
        // Load categories
        // --------------------------------------------------

        await loadCategories();


        // --------------------------------------------------
        // Load forecasts
        // --------------------------------------------------

        await loadForecasts();


        // --------------------------------------------------
        // Load comparison only after forecasts exist
        // --------------------------------------------------

        loadStoredModelComparison();

    }
);