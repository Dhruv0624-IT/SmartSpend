const API_URL = "http://127.0.0.1:8000";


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
// Escape HTML
// ======================================================

function escapeHTML(value) {

    if (value === null || value === undefined) {
        return "";
    }

    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


// ======================================================
// Load Dashboard
// ======================================================

async function loadDashboard() {

    const token =
        localStorage.getItem("smartspend_token");


    // ----------------------------------------------
    // Authentication Check
    // ----------------------------------------------

    if (!token) {

        window.location.href = "login.html";

        return;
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

            localStorage.removeItem(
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

        const name =
            escapeHTML(
                budget.name || "Budget"
            );


        const amount =
            Number(
                budget.amount || 0
            );


        const spent =
            Number(
                budget.spent || 0
            );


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

            <div class="budget-progress">
                <div
                    class="budget-progress-bar"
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


            localStorage.removeItem(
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