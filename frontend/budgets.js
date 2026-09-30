const API_URL = "http://127.0.0.1:8000";

let categories = [];


/* =========================
   AUTH
========================= */

function getToken() {
    return localStorage.getItem("smartspend_token");
}

function authHeaders() {
    return {
        "Authorization": `Bearer ${getToken()}`,
        "Content-Type": "application/json"
    };
}


/* =========================
   LOAD CATEGORIES
========================= */

async function loadCategories() {
    try {
        const response = await fetch(`${API_URL}/categories`, {
            headers: authHeaders()
        });

        if (response.status === 401) {
            window.location.href = "login.html";
            return;
        }

        if (!response.ok) {
            throw new Error("Failed to load categories");
        }

        categories = await response.json();

        const select = document.getElementById("budgetCategory");

        select.innerHTML = `<option value="">Select Category</option>`;

        categories
            .filter(category => category.type !== "income")
            .forEach(category => {
                const option = document.createElement("option");

                option.value = category.id;
                option.textContent = category.name;

                select.appendChild(option);
            });

    } catch (error) {
        console.error("Category loading error:", error);
    }
}


/* =========================
   LOAD BUDGETS
========================= */

async function loadBudgets() {
    try {
        const response = await fetch(`${API_URL}/budgets/`, {
            headers: authHeaders()
        });

        if (response.status === 401) {
            window.location.href = "login.html";
            return;
        }

        if (!response.ok) {
            throw new Error("Failed to load budgets");
        }

        const budgets = await response.json();

        await loadBudgetUsage(budgets);

    } catch (error) {
        console.error("Budget loading error:", error);

        document.getElementById("budget-list").innerHTML = `
            <div class="budget-empty">
                <h3>Unable to load budgets</h3>
                <p>Please check that the backend server is running.</p>
            </div>
        `;
    }
}


/* =========================
   LOAD BUDGET USAGE
========================= */

async function loadBudgetUsage(budgets) {
    try {
        const response = await fetch(`${API_URL}/analytics/budget-usage`, {
            headers: authHeaders()
        });

        if (!response.ok) {
            throw new Error("Failed to load budget usage");
        }

        const usageData = await response.json();

        displayBudgets(budgets, usageData);

    } catch (error) {
        console.error("Budget usage error:", error);

        // Display budgets even if usage analytics fails
        displayBudgets(budgets, []);
    }
}


/* =========================
   FIND CATEGORY
========================= */

function getCategoryName(categoryId) {
    const category = categories.find(
        category => category.id === categoryId
    );

    return category ? category.name : "Unknown";
}


/* =========================
   FIND BUDGET USAGE
========================= */

function findBudgetUsage(usageData, budgetId) {

    if (Array.isArray(usageData)) {
        return usageData.find(item => item.budget_id === budgetId);
    }

    if (usageData && Array.isArray(usageData.budgets)) {
        return usageData.budgets.find(item => item.budget_id === budgetId);
    }

    return null;
}


/* =========================
   DISPLAY BUDGETS
========================= */

function displayBudgets(budgets, usageData) {

    const container = document.getElementById("budget-list");

    if (!budgets || budgets.length === 0) {

        container.innerHTML = `
            <div class="budget-empty">
                <h3>No budgets found</h3>
                <p>Create your first budget to start tracking your spending.</p>
            </div>
        `;

        updateBudgetSummary([]);

        return;
    }

    let totalBudget = 0;
    let totalSpent = 0;

    container.innerHTML = "";

    budgets.forEach(budget => {

        const usage = findBudgetUsage(
            usageData,
            budget.id
        );

        const budgetAmount = Number(budget.amount) || 0;

        const spent = usage
            ? Number(
                usage.spent ??
                usage.total_spent ??
                usage.amount_spent ??
                0
            )
            : 0;

        const remaining = Math.max(
            budgetAmount - spent,
            0
        );

        const percentage = budgetAmount > 0
            ? (spent / budgetAmount) * 100
            : 0;

        const displayPercentage = Math.min(
            percentage,
            100
        );

        totalBudget += budgetAmount;
        totalSpent += spent;

        let statusClass = "safe";
        let statusText = "On Track";

        if (percentage >= 100) {
            statusClass = "danger";
            statusText = "Budget Exceeded";
        } else if (
            percentage >= Number(budget.alert_percentage)
        ) {
            statusClass = "warning";
            statusText = "Near Limit";
        }

        const categoryName = getCategoryName(
            budget.category_id
        );

        const card = document.createElement("div");

        card.className = "budget-card";

        card.innerHTML = `
            <div class="budget-card-header">

                <div class="budget-card-title">

                    <h3>
                        ${escapeHtml(budget.name)}
                    </h3>

                    <span class="budget-category">
                        ${escapeHtml(categoryName)}
                    </span>

                </div>

                <div class="budget-actions">

                    <button
                        class="budget-edit-button"
                        onclick="editBudget(${budget.id})"
                    >
                        Edit
                    </button>

                    <button
                        class="budget-delete-button"
                        onclick="deleteBudget(${budget.id})"
                    >
                        Delete
                    </button>

                </div>

            </div>


            <div class="budget-amount-row">

                <div class="budget-amount-item">

                    <span class="budget-amount-label">
                        Budget
                    </span>

                    <span class="budget-amount-value">
                        ${formatCurrency(budgetAmount)}
                    </span>

                </div>


                <div class="budget-amount-item">

                    <span class="budget-amount-label">
                        Spent
                    </span>

                    <span class="budget-amount-value expense-text">
                        ${formatCurrency(spent)}
                    </span>

                </div>


                <div class="budget-amount-item">

                    <span class="budget-amount-label">
                        Remaining
                    </span>

                    <span class="budget-amount-value income-text">
                        ${formatCurrency(remaining)}
                    </span>

                </div>

            </div>


            <div class="budget-progress-section">

                <div class="budget-progress-header">

                    <span class="budget-progress-label">
                        Spending Progress
                    </span>

                    <span class="budget-progress-percentage">
                        ${percentage.toFixed(1)}%
                    </span>

                </div>


                <div class="budget-progress-bar">

                    <div
                        class="budget-progress-fill budget-progress-${statusClass}"
                        style="width: ${displayPercentage}%"
                    ></div>

                </div>

            </div>


            <div class="budget-details">

                <div class="budget-detail-item">

                    <span class="budget-detail-label">
                        Period
                    </span>

                    <span class="budget-detail-value">
                        ${escapeHtml(budget.period)}
                    </span>

                </div>


                <div class="budget-detail-item">

                    <span class="budget-detail-label">
                        Start Date
                    </span>

                    <span class="budget-detail-value">
                        ${formatDate(budget.start_date)}
                    </span>

                </div>


                <div class="budget-detail-item">

                    <span class="budget-detail-label">
                        End Date
                    </span>

                    <span class="budget-detail-value">
                        ${formatDate(budget.end_date)}
                    </span>

                </div>


                <div class="budget-detail-item">

                    <span class="budget-detail-label">
                        Alert
                    </span>

                    <span class="budget-detail-value">
                        ${budget.alert_percentage}%
                    </span>

                </div>


                <div class="budget-detail-item">

                    <span class="budget-detail-label">
                        Status
                    </span>

                    <span class="budget-status budget-status-${statusClass}">
                        ${statusText}
                    </span>

                </div>

            </div>
        `;

        container.appendChild(card);
    });


    updateBudgetSummary(
        budgets,
        totalBudget,
        totalSpent
    );
}


/* =========================
   SUMMARY
========================= */

function updateBudgetSummary(
    budgets,
    totalBudget = 0,
    totalSpent = 0
) {

    const remaining = Math.max(
        totalBudget - totalSpent,
        0
    );

    document.getElementById(
        "total-budget"
    ).textContent = formatCurrency(totalBudget);

    document.getElementById(
        "total-budget-spent"
    ).textContent = formatCurrency(totalSpent);

    document.getElementById(
        "total-budget-remaining"
    ).textContent = formatCurrency(remaining);

    document.getElementById(
        "budget-count"
    ).textContent = budgets.length;
}


/* =========================
   ADD / EDIT BUDGET
========================= */

async function saveBudget(event) {

    event.preventDefault();

    const form = document.getElementById(
        "budgetForm"
    );

    const message = document.getElementById(
        "budgetMessage"
    );

    const editingId =
        form.dataset.editingId;


    const budgetData = {

        category_id: Number(
            document.getElementById(
                "budgetCategory"
            ).value
        ),

        name:
            document.getElementById(
                "budgetName"
            ).value.trim(),

        amount:
            Number(
                document.getElementById(
                    "budgetAmount"
                ).value
            ),

        period:
            document.getElementById(
                "budgetPeriod"
            ).value,

        start_date:
            new Date(
                document.getElementById(
                    "budgetStartDate"
                ).value
            ).toISOString(),

        end_date:
            new Date(
                document.getElementById(
                    "budgetEndDate"
                ).value
            ).toISOString(),

        alert_percentage:
            Number(
                document.getElementById(
                    "budgetAlertPercentage"
                ).value
            )
    };


    try {

        const url = editingId
            ? `${API_URL}/budgets/${editingId}`
            : `${API_URL}/budgets/`;

        const method = editingId
            ? "PUT"
            : "POST";


        const response = await fetch(
            url,
            {
                method: method,
                headers: authHeaders(),
                body: JSON.stringify(
                    budgetData
                )
            }
        );


        const data = await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Failed to save budget"
            );
        }


        closeBudgetModal();

        await loadBudgets();

    } catch (error) {

        console.error(
            "Save budget error:",
            error
        );

        message.textContent =
            error.message;

        message.style.color =
            "#dc2626";
    }
}


/* =========================
   EDIT BUDGET
========================= */

async function editBudget(id) {

    try {

        const response = await fetch(
            `${API_URL}/budgets/${id}`,
            {
                headers: authHeaders()
            }
        );


        if (!response.ok) {
            throw new Error(
                "Failed to load budget"
            );
        }


        const budget =
            await response.json();


        document.getElementById(
            "budgetCategory"
        ).value =
            budget.category_id;


        document.getElementById(
            "budgetName"
        ).value =
            budget.name;


        document.getElementById(
            "budgetAmount"
        ).value =
            budget.amount;


        document.getElementById(
            "budgetPeriod"
        ).value =
            budget.period;


        document.getElementById(
            "budgetStartDate"
        ).value =
            convertToDateTimeLocal(
                budget.start_date
            );


        document.getElementById(
            "budgetEndDate"
        ).value =
            convertToDateTimeLocal(
                budget.end_date
            );


        document.getElementById(
            "budgetAlertPercentage"
        ).value =
            budget.alert_percentage;


        const form =
            document.getElementById(
                "budgetForm"
            );

        form.dataset.editingId = id;


        document.getElementById(
            "budgetModalTitle"
        ).textContent =
            "Edit Budget";


        document.getElementById(
            "budgetMessage"
        ).textContent = "";


        document.getElementById(
            "budgetModal"
        ).classList.add("show");

    } catch (error) {

        console.error(
            "Edit budget error:",
            error
        );

        alert(error.message);
    }
}


/* =========================
   DELETE BUDGET
========================= */

async function deleteBudget(id) {

    const confirmed = confirm(
        "Are you sure you want to delete this budget?"
    );

    if (!confirmed) {
        return;
    }


    try {

        const response = await fetch(
            `${API_URL}/budgets/${id}`,
            {
                method: "DELETE",
                headers: authHeaders()
            }
        );


        if (!response.ok) {

            const data =
                await response.json();

            throw new Error(
                data.detail ||
                "Failed to delete budget"
            );
        }


        await loadBudgets();

    } catch (error) {

        console.error(
            "Delete budget error:",
            error
        );

        alert(error.message);
    }
}


/* =========================
   MODAL
========================= */

function openAddBudgetModal() {

    const form =
        document.getElementById(
            "budgetForm"
        );

    form.reset();

    delete form.dataset.editingId;


    document.getElementById(
        "budgetModalTitle"
    ).textContent =
        "Add Budget";


    document.getElementById(
        "budgetMessage"
    ).textContent = "";


    document.getElementById(
        "budgetModal"
    ).classList.add("show");
}


function closeBudgetModal() {

    const form =
        document.getElementById(
            "budgetForm"
        );

    form.reset();

    delete form.dataset.editingId;


    document.getElementById(
        "budgetModalTitle"
    ).textContent =
        "Add Budget";


    document.getElementById(
        "budgetMessage"
    ).textContent = "";


    document.getElementById(
        "budgetModal"
    ).classList.remove("show");
}


/* =========================
   FORMATTING
========================= */

function formatCurrency(amount) {

    return new Intl.NumberFormat(
        "en-IN",
        {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 2
        }
    ).format(amount);
}


function formatDate(dateString) {

    if (!dateString) {
        return "-";
    }

    const date =
        new Date(dateString);

    return date.toLocaleDateString(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric"
        }
    );
}


function convertToDateTimeLocal(
    dateString
) {

    const date =
        new Date(dateString);

    const year =
        date.getFullYear();

    const month =
        String(
            date.getMonth() + 1
        ).padStart(2, "0");

    const day =
        String(
            date.getDate()
        ).padStart(2, "0");

    const hours =
        String(
            date.getHours()
        ).padStart(2, "0");

    const minutes =
        String(
            date.getMinutes()
        ).padStart(2, "0");

    return `${year}-${month}-${day}T${hours}:${minutes}`;
}


/* =========================
   HTML ESCAPE
========================= */

function escapeHtml(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


/* =========================
   LOGOUT
========================= */

function logout() {

    localStorage.removeItem(
        "access_token"
    );

    window.location.href =
        "login.html";
}


/* =========================
   PAGE INITIALIZATION
========================= */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        if (!getToken()) {

            window.location.href =
                "login.html";

            return;
        }


        document.getElementById(
            "openAddBudget"
        ).addEventListener(
            "click",
            openAddBudgetModal
        );


        document.getElementById(
            "closeBudgetModal"
        ).addEventListener(
            "click",
            closeBudgetModal
        );


        document.getElementById(
            "cancelBudget"
        ).addEventListener(
            "click",
            closeBudgetModal
        );


        document.getElementById(
            "budgetForm"
        ).addEventListener(
            "submit",
            saveBudget
        );


        document.getElementById(
            "logoutButton"
        ).addEventListener(
            "click",
            logout
        );


        await loadCategories();

        await loadBudgets();
    }
);