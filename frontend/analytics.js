const API_URL = "http://127.0.0.1:8000";

const token = localStorage.getItem("smartspend_token");


// ==================================================
// AUTHENTICATION
// ==================================================

if (!token) {
    window.location.href = "login.html";
}


// ==================================================
// API REQUEST HELPER
// ==================================================

async function apiRequest(endpoint) {

    const response = await fetch(`${API_URL}${endpoint}`, {
        method: "GET",

        headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
        }
    });


    if (response.status === 401) {

        localStorage.removeItem("smartspend_token");

        window.location.href = "login.html";

        return null;
    }


    if (!response.ok) {

        const errorText = await response.text();

        console.error(
            `API Error ${response.status}:`,
            errorText
        );

        throw new Error(
            `API request failed: ${response.status}`
        );
    }


    return await response.json();
}


// ==================================================
// CURRENCY FORMATTER
// ==================================================

function formatCurrency(value) {

    return new Intl.NumberFormat("en-IN", {

        style: "currency",

        currency: "INR",

        maximumFractionDigits: 0

    }).format(Number(value || 0));
}


// ==================================================
// LOAD SUMMARY
// ==================================================

async function loadSummary() {

    try {

        const data = await apiRequest(
            "/analytics/summary"
        );


        if (!data) {
            return;
        }


        document.getElementById(
            "analytics-income"
        ).textContent =
            formatCurrency(data.total_income);


        document.getElementById(
            "analytics-expenses"
        ).textContent =
            formatCurrency(data.total_expenses);


        document.getElementById(
            "analytics-balance"
        ).textContent =
            formatCurrency(data.current_balance);


    } catch (error) {

        console.error(
            "Summary loading error:",
            error
        );

    }
}


// ==================================================
// LOAD AVERAGE DAILY SPENDING
// ==================================================

async function loadAverageDailySpending() {

    try {

        const data = await apiRequest(
            "/analytics/average-daily-spending"
        );


        if (!data) {
            return;
        }


        document.getElementById(
            "analytics-average"
        ).textContent =
            formatCurrency(
                data.average_daily_spending
            );


    } catch (error) {

        console.error(
            "Average spending error:",
            error
        );

    }
}


// ==================================================
// SPENDING BY CATEGORY
// ==================================================

async function loadCategoryChart() {

    try {

        const data = await apiRequest(
            "/analytics/category-spending"
        );


        if (!data) {
            return;
        }


        console.log(
            "Category spending:",
            data
        );


        const labels = data.map(item =>
            item.category
        );


        const values = data.map(item =>
            Number(
                item.total_spending ||
                item.total ||
                item.amount ||
                0
            )
        );


        const canvas =
            document.getElementById(
                "categoryChart"
            );


        if (!canvas) {
            return;
        }


        const ctx =
            canvas.getContext("2d");


        new Chart(ctx, {

            type: "doughnut",

            data: {

                labels: labels,

                datasets: [{

                    label: "Spending",

                    data: values

                }]

            },


            options: {

                responsive: true,

                maintainAspectRatio: false,


                plugins: {

                    legend: {

                        position: "bottom"

                    },


                    tooltip: {

                        callbacks: {

                            label: function(context) {

                                return (
                                    context.label +
                                    ": " +
                                    formatCurrency(
                                        context.raw
                                    )
                                );

                            }

                        }

                    }

                }

            }

        });

    } catch (error) {

        console.error(
            "Category chart error:",
            error
        );

    }
}


// ==================================================
// MONTHLY SPENDING
// ==================================================

async function loadMonthlyChart() {

    try {

        const data = await apiRequest(
            "/analytics/monthly-spending"
        );


        if (!data) {
            return;
        }


        console.log(
            "Monthly spending:",
            data
        );


        const labels = data.map(item =>
            item.month
        );


        const values = data.map(item =>
            Number(
                item.total_spending ||
                item.total ||
                item.amount ||
                0
            )
        );


        const canvas =
            document.getElementById(
                "monthlyChart"
            );


        if (!canvas) {
            return;
        }


        const ctx =
            canvas.getContext("2d");


        new Chart(ctx, {

            type: "line",

            data: {

                labels: labels,

                datasets: [{

                    label: "Monthly Spending",

                    data: values,

                    tension: 0.3,

                    fill: false

                }]

            },


            options: {

                responsive: true,

                maintainAspectRatio: false,


                scales: {

                    y: {

                        beginAtZero: true,


                        ticks: {

                            callback: function(value) {

                                return "₹" +
                                    Number(value)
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

                            label: function(context) {

                                return (
                                    "Spending: " +
                                    formatCurrency(
                                        context.raw
                                    )
                                );

                            }

                        }

                    }

                }

            }

        });

    } catch (error) {

        console.error(
            "Monthly chart error:",
            error
        );

    }
}


// ==================================================
// BUDGET USAGE
// ==================================================

async function loadBudgetChart() {

    try {

        const data = await apiRequest(
            "/analytics/budget-usage"
        );


        if (!data) {
            return;
        }


        console.log(
            "Budget usage:",
            data
        );


        const labels = data.map(item =>
            item.budget_name ||
            item.name ||
            "Budget"
        );


        const budgetValues = data.map(item =>
            Number(
                item.budget_amount ||
                item.amount ||
                0
            )
        );


        const spentValues = data.map(item =>
            Number(
                item.spent_amount ||
                item.spent ||
                0
            )
        );


        const canvas =
            document.getElementById(
                "budgetChart"
            );


        if (!canvas) {
            return;
        }


        const ctx =
            canvas.getContext("2d");


        new Chart(ctx, {

            type: "bar",

            data: {

                labels: labels,

                datasets: [

                    {

                        label: "Budget",

                        data: budgetValues

                    },

                    {

                        label: "Spent",

                        data: spentValues

                    }

                ]

            },


            options: {

                responsive: true,

                maintainAspectRatio: false,


                scales: {

                    y: {

                        beginAtZero: true,


                        ticks: {

                            callback: function(value) {

                                return "₹" +
                                    Number(value)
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

                            label: function(context) {

                                return (
                                    context.dataset.label +
                                    ": " +
                                    formatCurrency(
                                        context.raw
                                    )
                                );

                            }

                        }

                    }

                }

            }

        });

    } catch (error) {

        console.error(
            "Budget chart error:",
            error
        );

    }
}


// ==================================================
// RECURRING EXPENSES
// ==================================================

async function loadRecurringExpenses() {

    const container =
        document.getElementById(
            "recurring-container"
        );


    if (!container) {
        return;
    }


    try {

        const data = await apiRequest(
            "/analytics/recurring-expenses"
        );


        if (!data) {
            return;
        }


        console.log(
            "Recurring expenses:",
            data
        );


        let html = `

            <div class="recurring-summary">

                <div class="recurring-item">

                    <span>
                        Total Recurring Expense
                    </span>

                    <strong>
                        ${formatCurrency(
                            data.total_recurring_expense
                        )}
                    </strong>

                </div>


                <div class="recurring-item">

                    <span>
                        Recurring Transactions
                    </span>

                    <strong>
                        ${
                            data.recurring_transaction_count || 0
                        }
                    </strong>

                </div>

            </div>

        `;


        // IMPORTANT:
        // Backend field is recurring_by_category

        if (
            data.recurring_by_category &&
            data.recurring_by_category.length > 0
        ) {

            html += `

                <div class="recurring-category-list">

            `;


            data.recurring_by_category.forEach(item => {

                html += `

                    <div class="recurring-category-row">

                        <span>
                            ${item.category}
                        </span>

                        <strong>
                            ${formatCurrency(
                                item.total
                            )}
                        </strong>

                    </div>

                `;

            });


            html += `

                </div>

            `;

        } else {

            html += `

                <div class="analytics-empty">

                    No recurring expenses found.

                </div>

            `;

        }


        container.innerHTML = html;


    } catch (error) {

        console.error(
            "Recurring expenses error:",
            error
        );


        container.innerHTML = `

            <div class="analytics-empty">

                Unable to load recurring expenses.

            </div>

        `;

    }
}


// ==================================================
// LOGOUT
// ==================================================

function logout() {

    localStorage.removeItem(
        "smartspend_token"
    );


    window.location.href =
        "login.html";
}


// ==================================================
// INITIALIZE ANALYTICS
// ==================================================

document.addEventListener(
    "DOMContentLoaded",
    async function() {

        console.log(
            "SmartSpend Analytics loaded."
        );


        await loadSummary();

        await loadAverageDailySpending();

        await loadCategoryChart();

        await loadMonthlyChart();

        await loadBudgetChart();

        await loadRecurringExpenses();

    }
);