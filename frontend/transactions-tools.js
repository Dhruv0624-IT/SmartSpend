// ======================================================
// Transactions page: search, filters, CSV import / export
//
// transactions.js calls buildTransactionQuery() every time it
// loads the list, so the table always matches the filter bar.
// ======================================================

function getTransactionFilters() {

    const value = id => {
        const element = document.getElementById(id);
        return element ? element.value.trim() : "";
    };

    const [sortBy, order] = (value("filterSort") || "date:desc").split(":");

    return {
        search: value("filterSearch"),
        transaction_type: value("filterType"),
        category_id: value("filterCategory"),
        start_date: value("filterStart"),
        end_date: value("filterEnd"),
        sort_by: sortBy,
        order: order,
    };
}

// "?search=tea&transaction_type=expense" (empty values are left out)
function buildTransactionQuery() {

    const params = new URLSearchParams();

    Object.entries(getTransactionFilters()).forEach(([key, value]) => {
        if (value) {
            params.set(key, value);
        }
    });

    const text = params.toString();

    return text ? `?${text}` : "";
}

function hasActiveFilters() {

    const filters = getTransactionFilters();

    // Sorting only changes the order, so it does not count as a filter.
    return Boolean(
        filters.search || filters.transaction_type || filters.category_id ||
        filters.start_date || filters.end_date
    );
}

// "(12 shown)" next to the table title while a filter is active.
function updateFilterResultCount(count) {

    const element = document.getElementById("filter-result-count");

    if (!element) {
        return;
    }

    element.textContent = hasActiveFilters() ? `(${count} shown, filtered)` : "";
}

function showImportMessage(text, success = true) {

    const element = document.getElementById("import-message");

    if (!element) {
        return;
    }

    element.textContent = text;
    element.style.color = success ? "#15803d" : "#b91c1c";
}

// Nicely formats the error the API sends for a bad CSV.
function describeImportError(detail) {

    if (typeof detail === "string") {
        return detail;
    }

    if (!detail) {
        return "Import failed.";
    }

    if (Array.isArray(detail.errors)) {

        const rows = detail.errors
            .slice(0, 5)
            .map(item => `row ${item.row}: ${item.error}`)
            .join("; ");

        return `${detail.message} ${rows}` +
            (detail.total_errors > 5 ? ` (and ${detail.total_errors - 5} more)` : "");
    }

    if (detail.missing_categories) {
        return `${detail.message}: ${detail.missing_categories.join(", ")}`;
    }

    if (detail.missing_columns) {
        return `${detail.message}: ${detail.missing_columns.join(", ")}`;
    }

    return detail.message || "Import failed.";
}

async function importCsvFile(file) {

    const token = getAuthToken();

    if (!token) {
        redirectToLogin();
        return;
    }

    // Offer to create categories that do not exist yet, instead of failing.
    const createMissing = window.confirm(
        "If the file uses categories you do not have yet, create them automatically?\n\n" +
        "OK = create them     Cancel = stop and tell me which are missing"
    );

    const params = new URLSearchParams({
        skip_duplicates: "true",
        create_missing_categories: createMissing ? "true" : "false",
    });

    const body = new FormData();
    body.append("file", file);

    showImportMessage("Importing...", true);

    try {

        const response = await fetch(
            `${API_URL}/import/csv?${params}`,
            {
                method: "POST",
                headers: { "Authorization": `Bearer ${token}` },
                body: body,
            }
        );

        if (response.status === 401) {
            redirectToLogin();
            return;
        }

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            showImportMessage(describeImportError(data.detail), false);
            return;
        }

        let message = `Imported ${data.imported_rows} transaction(s).`;

        if (data.skipped_duplicates) {
            message += ` Skipped ${data.skipped_duplicates} that were already saved.`;
        }

        if (data.categories_created && data.categories_created.length) {
            message += ` Created categories: ${data.categories_created.join(", ")}.`;
        }

        showImportMessage(message, true);

        await loadTransactions();

    } catch (error) {

        console.error("CSV import failed:", error);
        showImportMessage("Could not reach the server. Is it running?", false);
    }
}

async function exportCsv() {

    const token = getAuthToken();

    if (!token) {
        redirectToLogin();
        return;
    }

    try {

        // Exports exactly what the filters are showing.
        const response = await fetch(
            `${API_URL}/export/csv${buildTransactionQuery()}`,
            { headers: { "Authorization": `Bearer ${token}` } }
        );

        if (response.status === 401) {
            redirectToLogin();
            return;
        }

        if (!response.ok) {
            throw new Error(`Export failed (${response.status})`);
        }

        const blob = await response.blob();
        const link = document.createElement("a");

        link.href = URL.createObjectURL(blob);
        link.download = `smartspend_transactions_${new Date().toISOString().slice(0, 10)}.csv`;

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(link.href);

    } catch (error) {

        console.error("CSV export failed:", error);
        showImportMessage("Could not export the file. Please try again.", false);
    }
}

async function fillCategoryFilter() {

    const select = document.getElementById("filterCategory");
    const token = getAuthToken();

    if (!select || !token) {
        return;
    }

    try {

        const response = await fetch(
            `${API_URL}/categories/`,
            { headers: { "Authorization": `Bearer ${token}` } }
        );

        if (!response.ok) {
            return;
        }

        (await response.json()).forEach(category => {

            const option = document.createElement("option");

            option.value = category.id;
            option.textContent = category.name;

            select.appendChild(option);
        });

    } catch (error) {
        console.error("Could not load categories for the filter:", error);
    }
}

document.addEventListener("DOMContentLoaded", () => {

    const reload = () => loadTransactions();

    fillCategoryFilter();

    // Search while typing, but wait until the user pauses.
    let timer = null;

    document.getElementById("filterSearch").addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(reload, 300);
    });

    ["filterType", "filterCategory", "filterStart", "filterEnd", "filterSort"]
        .forEach(id => document.getElementById(id).addEventListener("change", reload));

    // Pressing Enter in the search box must not submit the form / reload the page.
    document.getElementById("filterForm").addEventListener("submit", event => event.preventDefault());

    document.getElementById("clearFilters").addEventListener("click", () => {
        document.getElementById("filterForm").reset();
        reload();
    });

    document.getElementById("exportCsvButton").addEventListener("click", exportCsv);

    const fileInput = document.getElementById("importCsvFile");

    document.getElementById("importCsvButton").addEventListener("click", () => fileInput.click());

    fileInput.addEventListener("change", () => {

        const file = fileInput.files[0];

        fileInput.value = "";   // lets the same file be chosen again later

        if (file) {
            importCsvFile(file);
        }
    });
});
