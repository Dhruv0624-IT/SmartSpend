

// ======================================================
// Currency Formatter
// ======================================================

function formatCurrency(value) {

    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0
    }).format(value || 0);

}


// ======================================================
// Load Dashboard
// ======================================================

async function loadDashboard() {

    const token =
        sessionStorage.getItem("smartspend_token");


    // ----------------------------------------------
    // Authentication Check
    // ----------------------------------------------

    if (!token) {

        window.location.href = "login.html";

        return;
    }


    // Add any recurring transactions that came due (best effort: ignore failures)
    try {
        await fetch(
            `${API_URL}/transactions/recurring/run`,
            {
                method: "POST",
                headers: { "Authorization": `Bearer ${token}` }
            }
        );
    } catch (error) {
        console.warn("Could not run recurring transactions:", error);
    }

    try {

        const response = await fetch(
            `${API_URL}/dashboard/summary`,
            {
                method: "GET",

                headers: {
                    "Authorization":
                        `Bearer ${token}`
                }
            }
        );


        // ------------------------------------------
        // Token expired / invalid
        // ------------------------------------------

        if (response.status === 401) {

            sessionStorage.removeItem(
                "smartspend_token"
            );

            sessionStorage.clear();

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            throw new Error(
                "Failed to load dashboard."
            );
        }


        const data =
            await response.json();


        // ==================================================
        // SUMMARY
        // ==================================================

        const summary =
            data.summary || {};


        document.getElementById(
            "total-income"
        ).textContent =
            formatCurrency(
                summary.total_income
            );


        document.getElementById(
            "total-expenses"
        ).textContent =
            formatCurrency(
                summary.total_expenses
            );


        document.getElementById(
            "current-balance"
        ).textContent =
            formatCurrency(
                summary.current_balance
            );


        document.getElementById(
            "transaction-count"
        ).textContent =
            summary.transaction_count || 0;


        // ==================================================
        // CATEGORY SPENDING
        // ==================================================

        displayCategories(
            data.category_spending || []
        );


        // ==================================================
        // BUDGET USAGE
        // ==================================================

        displayBudgets(
            data.budget_usage || []
        );


        // ==================================================
        // RECURRING EXPENSES
        // ==================================================

        const recurring =
            data.recurring_expenses || {};


        document.getElementById(
            "recurring-total"
        ).textContent =
            formatCurrency(
                recurring.total_recurring_expense
            );


        document.getElementById(
            "recurring-count"
        ).textContent =
            recurring.recurring_transaction_count || 0;


        // ==================================================
        // BUDGET ALERTS + THIS MONTH
        // ==================================================

        displayAlerts(
            data.alerts || []
        );

        displayMonthOverview(
            data.this_month
        );


        // ==================================================
        // CHARTS
        // ==================================================

        createDashboardCharts(data);


    } catch (error) {

        console.error(
            "Dashboard error:",
            error
        );

        document.getElementById(
            "category-list"
        ).innerHTML =
            "<p>Unable to load dashboard data.</p>";


        document.getElementById(
            "budget-list"
        ).innerHTML =
            "<p>Unable to load dashboard data.</p>";
    }
}


// ======================================================
// Budget alerts
// ======================================================

function displayAlerts(alerts) {

    const container =
        document.getElementById("alert-list");

    if (!container) {
        return;
    }

    if (!alerts.length) {

        container.innerHTML = "";
        container.hidden = true;

        return;
    }

    container.hidden = false;

    container.innerHTML = alerts.map(alert => `
        <div class="alert-banner alert-${escapeHtml(alert.status)}">
            <strong>
                ${alert.status === "exceeded" ? "Over budget" : "Almost there"}
            </strong>
            <span>${escapeHtml(alert.message)}</span>
        </div>
    `).join("");
}


// ======================================================
// This month at a glance
// ======================================================

function displayMonthOverview(month) {

    const panel =
        document.getElementById("month-overview");

    if (!panel || !month) {
        return;
    }

    const set = (id, text) => {
        const element = document.getElementById(id);

        if (element) {
            element.textContent = text;
        }
    };

    set("month-label", month.month);
    set("month-income", formatCurrency(month.income));
    set("month-expenses", formatCurrency(month.expenses));
    set("month-projected", formatCurrency(month.projected_month_end_expenses));

    set(
        "month-savings-rate",
        month.savings_rate === null || month.savings_rate === undefined
            ? "-"
            : `${month.savings_rate}%`
    );

    // Compare with last month
    const change = document.getElementById("month-change");

    if (change) {

        const previous =
            month.previous_month || {};

        if (
            month.expense_change_percent === null ||
            month.expense_change_percent === undefined
        ) {

            change.textContent =
                "No spending recorded last month to compare with.";

            change.className = "month-change";

        } else {

            const percent = month.expense_change_percent;
            const direction = percent > 0 ? "more" : "less";

            change.textContent =
                `${Math.abs(percent)}% ${direction} than last month ` +
                `(${formatCurrency(previous.expenses)} in ${previous.month}).`;

            change.className =
                "month-change " + (percent > 0 ? "worse" : "better");
        }
    }
}


// ======================================================
// Display Categories
// ======================================================

function displayCategories(categories) {

    const container =
        document.getElementById(
            "category-list"
        );


    if (!container) {
        return;
    }


    if (!categories.length) {

        container.innerHTML =
            "<p>No spending data available.</p>";

        return;
    }


    container.innerHTML = "";


    categories.forEach(category => {

        const name =
            escapeHTML(
                category.category
            );


        const total =
            Number(
                category.total || 0
            );


        const item =
            document.createElement("div");


        item.className =
            "category-item";


        item.innerHTML = `
            <div>
                <strong>${name}</strong>
            </div>

            <div>
                <strong>
                    ${formatCurrency(total)}
                </strong>
            </div>
        `;


        container.appendChild(item);

    });
}


// ======================================================
// Display Budgets
// ======================================================

function displayBudgets(budgets) {

    const container =
        document.getElementById(
            "budget-list"
        );


    if (!container) {
        return;
    }


    if (!budgets.length) {

        container.innerHTML =
            "<p>No budgets available.</p>";

        return;
    }


    container.innerHTML = "";


    budgets.forEach(budget => {

        // The API sends budget_name / budget_amount / total_spent.
        // (The old code read name / amount / spent, so this panel
        // always showed zero.)
        const name =
            escapeHTML(
                budget.budget_name || budget.name || "Budget"
            );


        const amount =
            Number(
                budget.budget_amount ?? budget.amount ?? 0
            );


        const spent =
            Number(
                budget.total_spent ?? budget.spent ?? 0
            );


        const barClass =
            budget.status === "exceeded"
                ? "budget-progress-danger"
                : budget.status === "warning"
                    ? "budget-progress-warning"
                    : "budget-progress-safe";


        const remaining =
            Math.max(
                amount - spent,
                0
            );


        const percentage =
            amount > 0
                ? Math.min(
                    (spent / amount) * 100,
                    100
                )
                : 0;


        const item =
            document.createElement("div");


        item.className =
            "budget-item";


        item.innerHTML = `
            <div>
                <strong>${name}</strong>
            </div>

            <div>
                <span>
                    ${formatCurrency(spent)}
                    /
                    ${formatCurrency(amount)}
                </span>
            </div>

            <div class="budget-progress-bar">
                <div
                    class="budget-progress-fill ${barClass}"
                    style="width: ${percentage}%"
                ></div>
            </div>

            <div>
                <span>
                    ${formatCurrency(remaining)}
                    remaining
                </span>
            </div>
        `;


        container.appendChild(item);

    });
}


// ======================================================
// Dashboard Charts
// ======================================================

function createDashboardCharts(data) {

    if (typeof Chart === "undefined") {

        console.error(
            "Chart.js is not loaded."
        );

        return;
    }


    const categories =
        data.category_spending || [];


    const labels =
        categories.map(
            item => item.category
        );


    const values =
        categories.map(
            item => Number(
                item.total || 0
            )
        );


    // ==================================================
    // Expense Distribution
    // ==================================================

    const expenseCanvas =
        document.getElementById(
            "expenseChart"
        );


    if (expenseCanvas) {

        new Chart(
            expenseCanvas,
            {
                type: "doughnut",

                data: {

                    labels: labels,

                    datasets: [
                        {
                            data: values
                        }
                    ]
                },

                options: {

                    responsive: true,

                    maintainAspectRatio: false,

                    plugins: {

                        legend: {
                            position: "bottom"
                        }

                    }
                }
            }
        );
    }


    // ==================================================
    // Spending by Category
    // ==================================================

    const categoryCanvas =
        document.getElementById(
            "categoryChart"
        );


    if (categoryCanvas) {

        new Chart(
            categoryCanvas,
            {
                type: "bar",

                data: {

                    labels: labels,

                    datasets: [
                        {
                            label:
                                "Spending",

                            data:
                                values
                        }
                    ]
                },

                options: {

                    responsive: true,

                    maintainAspectRatio: false,

                    scales: {

                        y: {
                            beginAtZero: true
                        }

                    },

                    plugins: {

                        legend: {
                            display: false
                        }

                    }
                }
            }
        );
    }


    // ==================================================
    // Income vs Expenses
    // ==================================================

    const incomeExpenseCanvas =
        document.getElementById(
            "incomeExpenseChart"
        );


    if (incomeExpenseCanvas) {

        const summary =
            data.summary || {};


        new Chart(
            incomeExpenseCanvas,
            {
                type: "bar",

                data: {

                    labels: [
                        "Income",
                        "Expenses"
                    ],

                    datasets: [
                        {
                            label:
                                "Amount",

                            data: [
                                Number(
                                    summary.total_income || 0
                                ),

                                Number(
                                    summary.total_expenses || 0
                                )
                            ]
                        }
                    ]
                },

                options: {

                    responsive: true,

                    maintainAspectRatio: false,

                    scales: {

                        y: {
                            beginAtZero: true
                        }

                    },

                    plugins: {

                        legend: {
                            display: false
                        }

                    }
                }
            }
        );
    }
}


// ======================================================
// Logout
// ======================================================

const logoutLink =
    document.getElementById(
        "logout-link"
    );


if (logoutLink) {

    logoutLink.addEventListener(
        "click",
        function(event) {

            event.preventDefault();


            sessionStorage.removeItem(
                "smartspend_token"
            );

            sessionStorage.clear();


            window.location.href =
                "login.html";

        }
    );
}


// ======================================================
// Add Transaction
// ======================================================

const addTransactionButton =
    document.getElementById(
        "add-transaction-button"
    );


if (addTransactionButton) {

    addTransactionButton.addEventListener(
        "click",
        function() {

            window.location.href =
                "transactions.html";

        }
    );
}


// ======================================================
// Start Dashboard
// ======================================================

document.addEventListener(
    "DOMContentLoaded",
    function() {

        loadDashboard();

    }
);