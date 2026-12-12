// ======================================================
// Transactions page: search, filters, paging, CSV import / export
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

// ---------- Paging ----------

let currentPage = 0;
let pageSize = 50;
let totalMatches = 0;

// Filters + the page we are on. Only the list uses this: export and the
// summary cards must cover every matching row, not just one page.
function buildTransactionListQuery() {

    const params = new URLSearchParams(buildTransactionQuery().slice(1));

    params.set("limit", String(pageSize));
    params.set("offset", String(currentPage * pageSize));

    return `?${params.toString()}`;
}

function resetToFirstPage() {
    currentPage = 0;
}

function lastPageIndex() {
    return Math.max(0, Math.ceil(totalMatches / pageSize) - 1);
}

function updatePager(shownCount) {

    const pager = document.getElementById("pager");

    if (!pager) {
        return;
    }

    pager.hidden = totalMatches === 0;

    const first = totalMatches === 0 ? 0 : currentPage * pageSize + 1;
    const last = currentPage * pageSize + shownCount;

    document.getElementById("pager-info").textContent =
        `Showing ${first}-${last} of ${totalMatches}`;

    document.getElementById("pagePrev").disabled = currentPage <= 0;
    document.getElementById("pageNext").disabled = currentPage >= lastPageIndex();
}

// The four cards cover everything the filters match, not only this page.
async function refreshTransactionSummary() {

    const token = getAuthToken();

    if (!token) {
        return;
    }

    try {

        const response = await fetch(
            `${API_URL}/transactions/summary${buildTransactionQuery()}`,
            { headers: { "Authorization": `Bearer ${token}` } }
        );

        if (!response.ok) {
            return;
        }

        const data = await response.json();
        const setText = (id, text) => {
            const element = document.getElementById(id);
            if (element) {
                element.textContent = text;
            }
        };

        setText("transaction-total", data.transaction_count);
        setText("transaction-income", formatCurrency(data.total_income));
        setText("transaction-expenses", formatCurrency(data.total_expenses));
        setText("transaction-balance", formatCurrency(data.current_balance));

    } catch (error) {
        console.error("Could not load the totals:", error);
    }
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
    // count = every row matching the filters (not just this page)

    const element = document.getElementById("filter-result-count");

    if (!element) {
        return;
    }

    element.textContent = hasActiveFilters() ? `(${count} match, filtered)` : "";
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

// ---------- Import dialog ----------

const IMPORT_FIELD_LABELS = {
    transaction_date: "Date (required)",
    description: "Description",
    amount: "Amount",
    debit: "Debit (money out)",
    credit: "Credit (money in)",
    transaction_type: "Type (income / expense)",
    category: "Category",
    merchant: "Merchant",
    payment_method: "Payment method",
};

const SIGN_OF_AMOUNT = "__sign__";

let pendingImportFile = null;

function setImportDialogMessage(text, success = false) {

    const element = document.getElementById("importDialogMessage");

    element.textContent = text;
    element.style.color = success ? "#15803d" : "#b91c1c";
}

function closeImportDialog() {

    document.getElementById("importModal").classList.remove("show");
    pendingImportFile = null;
}

function currentImportMapping() {

    const mapping = {};

    document.querySelectorAll("#importMapping select").forEach(select => {
        mapping[select.dataset.field] = select.value || null;
    });

    return mapping;
}

// Returns a problem description, or "" when the mapping can work.
function checkImportMapping(mapping) {

    if (!mapping.transaction_date) {
        return "Choose which column holds the date.";
    }

    const hasSplit = mapping.debit || mapping.credit;

    if (!hasSplit && !mapping.amount) {
        return "Choose an Amount column, or Debit / Credit columns.";
    }

    if (!hasSplit && !mapping.transaction_type) {
        return "Choose a Type column, or pick \"Sign of amount\" if expenses are negative.";
    }

    return "";
}

function renderImportPreview(preview) {

    const head = preview.columns.map(c => `<th>${escapeHTML(c)}</th>`).join("");

    const rows = preview.sample_rows.map(row =>
        "<tr>" + preview.columns.map(c => `<td>${escapeHTML(row[c] || "")}</td>`).join("") + "</tr>"
    ).join("");

    document.getElementById("importPreview").innerHTML =
        `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;

    document.getElementById("importFileName").textContent =
        `${preview.filename} - ${preview.total_rows} row(s)`;

    const box = document.getElementById("importMapping");

    box.innerHTML = "";

    preview.fields.forEach(field => {

        const label = document.createElement("label");

        label.append(IMPORT_FIELD_LABELS[field] || field);

        const select = document.createElement("select");

        select.dataset.field = field;

        const none = document.createElement("option");
        none.value = "";
        none.textContent = "- not in this file -";
        select.appendChild(none);

        if (field === "transaction_type") {
            const sign = document.createElement("option");
            sign.value = SIGN_OF_AMOUNT;
            sign.textContent = "Sign of amount (negative = expense)";
            select.appendChild(sign);
        }

        preview.columns.forEach(column => {
            const option = document.createElement("option");
            option.value = column;
            option.textContent = column;
            select.appendChild(option);
        });

        select.value = preview.suggested_mapping[field] || "";

        label.appendChild(select);
        box.appendChild(label);
    });

    document.getElementById("importDayFirst").checked = Boolean(preview.day_first_suggested);
}

async function openImportDialog(file) {

    const token = getAuthToken();

    if (!token) {
        redirectToLogin();
        return;
    }

    showImportMessage("Reading the file...", true);

    const body = new FormData();
    body.append("file", file);

    try {

        const response = await fetch(
            `${API_URL}/import/csv/preview`,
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

        showImportMessage("", true);

        pendingImportFile = file;
        renderImportPreview(data);
        setImportDialogMessage("");
        document.getElementById("importModal").classList.add("show");

    } catch (error) {

        console.error("CSV preview failed:", error);
        showImportMessage("Could not reach the server. Is it running?", false);
    }
}

async function confirmImport() {

    const token = getAuthToken();

    if (!token) {
        redirectToLogin();
        return;
    }

    if (!pendingImportFile) {
        return;
    }

    const mapping = currentImportMapping();
    const problem = checkImportMapping(mapping);

    if (problem) {
        setImportDialogMessage(problem);
        return;
    }

    const params = new URLSearchParams({
        skip_duplicates: String(document.getElementById("importSkipDup").checked),
        create_missing_categories: String(document.getElementById("importCreateCats").checked),
        day_first: String(document.getElementById("importDayFirst").checked),
        mapping: JSON.stringify(mapping),
    });

    const body = new FormData();
    body.append("file", pendingImportFile);

    const button = document.getElementById("importConfirm");

    button.disabled = true;
    setImportDialogMessage("Importing...", true);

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
            // Stay open so the user can fix the mapping and try again.
            setImportDialogMessage(describeImportError(data.detail));
            return;
        }

        let message = `Imported ${data.imported_rows} transaction(s).`;

        if (data.skipped_duplicates) {
            message += ` Skipped ${data.skipped_duplicates} that were already saved.`;
        }

        if (data.categories_created && data.categories_created.length) {
            message += ` Created categories: ${data.categories_created.join(", ")}.`;
        }

        closeImportDialog();
        showImportMessage(message, true);

        resetToFirstPage();
        await loadTransactions();

    } catch (error) {

        console.error("CSV import failed:", error);
        setImportDialogMessage("Could not reach the server. Is it running?");

    } finally {

        button.disabled = false;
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

    const reload = () => { resetToFirstPage(); loadTransactions(); };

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
            openImportDialog(file);
        }
    });

    document.getElementById("importClose").addEventListener("click", closeImportDialog);
    document.getElementById("importCancel").addEventListener("click", closeImportDialog);
    document.getElementById("importConfirm").addEventListener("click", confirmImport);

    document.getElementById("pageSize").addEventListener("change", event => {
        pageSize = Number(event.target.value) || 50;
        resetToFirstPage();
        loadTransactions();
    });

    document.getElementById("pagePrev").addEventListener("click", () => {
        if (currentPage > 0) {
            currentPage -= 1;
            loadTransactions();
        }
    });

    document.getElementById("pageNext").addEventListener("click", () => {
        if (currentPage < lastPageIndex()) {
            currentPage += 1;
            loadTransactions();
        }
    });
});
