const API_URL = "http://127.0.0.1:8000";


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
   LOAD SAVINGS GOALS
========================= */

async function loadGoals() {

    try {

        const response = await fetch(
            `${API_URL}/savings-goals/`,
            {
                headers: authHeaders()
            }
        );


        if (response.status === 401) {

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            throw new Error(
                "Failed to load savings goals"
            );
        }


        const goals =
            await response.json();


        displayGoals(goals);

    } catch (error) {

        console.error(
            "Savings goals loading error:",
            error
        );


        document.getElementById(
            "goal-list"
        ).innerHTML = `
            <div class="goal-empty">
                <h3>Unable to load savings goals</h3>
                <p>
                    Please check that the backend server is running.
                </p>
            </div>
        `;
    }
}


/* =========================
   DISPLAY GOALS
========================= */

function displayGoals(goals) {

    const container =
        document.getElementById(
            "goal-list"
        );


    if (!goals || goals.length === 0) {

        container.innerHTML = `
            <div class="goal-empty">
                <h3>No savings goals found</h3>
                <p>
                    Create your first savings goal to start planning for the future.
                </p>
            </div>
        `;


        updateGoalSummary([]);

        return;
    }


    let totalTarget = 0;
    let totalSaved = 0;


    container.innerHTML = "";


    goals.forEach(goal => {

        const target =
            Number(goal.target_amount) || 0;

        const saved =
            Number(goal.current_amount) || 0;

        const remaining =
            Math.max(
                target - saved,
                0
            );


        const percentage =
            target > 0
                ? (saved / target) * 100
                : 0;


        const displayPercentage =
            Math.min(
                percentage,
                100
            );


        totalTarget += target;
        totalSaved += saved;


        let statusClass =
            "active";

        let statusText =
            "In Progress";


        if (saved >= target) {

            statusClass =
                "complete";

            statusText =
                "Goal Completed";

        } else if (saved > target) {

            statusClass =
                "over";

            statusText =
                "Target Exceeded";
        }


        const deadlineText =
            goal.deadline
                ? formatDate(goal.deadline)
                : "No deadline";


        const card =
            document.createElement(
                "div"
            );


        card.className =
            "goal-card";


        card.innerHTML = `

            <div class="goal-card-header">

                <div class="goal-card-title">

                    <h3>
                        ${escapeHtml(goal.name)}
                    </h3>

                    ${
                        goal.description
                            ? `
                                <span class="goal-description">
                                    ${escapeHtml(
                                        goal.description
                                    )}
                                </span>
                              `
                            : ""
                    }

                </div>


                <div class="goal-actions">

                    <button
                        class="goal-edit-button"
                        onclick="editGoal(${goal.id})"
                    >
                        Edit
                    </button>


                    <button
                        class="goal-delete-button"
                        onclick="deleteGoal(${goal.id})"
                    >
                        Delete
                    </button>

                </div>

            </div>


            <div class="goal-amount-row">

                <div class="goal-amount-item">

                    <span class="goal-amount-label">
                        Target
                    </span>

                    <span class="goal-amount-value">
                        ${formatCurrency(target)}
                    </span>

                </div>


                <div class="goal-amount-item">

                    <span class="goal-amount-label">
                        Saved
                    </span>

                    <span class="goal-amount-value income-text">
                        ${formatCurrency(saved)}
                    </span>

                </div>


                <div class="goal-amount-item">

                    <span class="goal-amount-label">
                        Remaining
                    </span>

                    <span class="goal-amount-value">
                        ${formatCurrency(remaining)}
                    </span>

                </div>

            </div>


            <div class="goal-progress-section">

                <div class="goal-progress-header">

                    <span class="goal-progress-label">
                        Savings Progress
                    </span>


                    <span class="goal-progress-percentage">
                        ${percentage.toFixed(1)}%
                    </span>

                </div>


                <div class="goal-progress-bar">

                    <div
                        class="goal-progress-fill goal-progress-${statusClass}"
                        style="width: ${displayPercentage}%"
                    ></div>

                </div>

            </div>


            <div class="goal-details">

                <div class="goal-detail-item">

                    <span class="goal-detail-label">
                        Deadline
                    </span>

                    <span class="goal-detail-value">
                        ${deadlineText}
                    </span>

                </div>


                <div class="goal-detail-item">

                    <span class="goal-detail-label">
                        Status
                    </span>

                    <span class="goal-status goal-status-${statusClass}">
                        ${statusText}
                    </span>

                </div>

            </div>
        `;


        container.appendChild(card);
    });


    updateGoalSummary(
        goals,
        totalTarget,
        totalSaved
    );
}


/* =========================
   SUMMARY
========================= */

function updateGoalSummary(
    goals,
    totalTarget = 0,
    totalSaved = 0
) {

    const remaining =
        Math.max(
            totalTarget - totalSaved,
            0
        );


    document.getElementById(
        "total-target"
    ).textContent =
        formatCurrency(totalTarget);


    document.getElementById(
        "total-saved"
    ).textContent =
        formatCurrency(totalSaved);


    document.getElementById(
        "total-goal-remaining"
    ).textContent =
        formatCurrency(remaining);


    document.getElementById(
        "goal-count"
    ).textContent =
        goals.length;
}


/* =========================
   SAVE GOAL
========================= */

async function saveGoal(event) {

    event.preventDefault();


    const form =
        document.getElementById(
            "goalForm"
        );


    const message =
        document.getElementById(
            "goalMessage"
        );


    const editingId =
        form.dataset.editingId;


    const goalData = {

        name:
            document.getElementById(
                "goalName"
            ).value.trim(),

        target_amount:
            Number(
                document.getElementById(
                    "goalTargetAmount"
                ).value
            ),

        current_amount:
            Number(
                document.getElementById(
                    "goalCurrentAmount"
                ).value
            ),

        deadline:
            document.getElementById(
                "goalDeadline"
            ).value
                ? new Date(
                    document.getElementById(
                        "goalDeadline"
                    ).value
                ).toISOString()
                : null,

        description:
            document.getElementById(
                "goalDescription"
            ).value.trim() || null
    };


    try {

        const url =
            editingId
                ? `${API_URL}/savings-goals/${editingId}`
                : `${API_URL}/savings-goals/`;


        const method =
            editingId
                ? "PUT"
                : "POST";


        const response =
            await fetch(
                url,
                {
                    method: method,
                    headers: authHeaders(),
                    body: JSON.stringify(
                        goalData
                    )
                }
            );


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Failed to save savings goal"
            );
        }


        closeGoalModal();


        await loadGoals();

    } catch (error) {

        console.error(
            "Save goal error:",
            error
        );


        message.textContent =
            error.message;


        message.style.color =
            "#dc2626";
    }
}


/* =========================
   EDIT GOAL
========================= */

async function editGoal(id) {

    try {

        const response =
            await fetch(
                `${API_URL}/savings-goals/${id}`,
                {
                    headers: authHeaders()
                }
            );


        if (!response.ok) {

            throw new Error(
                "Failed to load savings goal"
            );
        }


        const goal =
            await response.json();


        document.getElementById(
            "goalName"
        ).value =
            goal.name;


        document.getElementById(
            "goalTargetAmount"
        ).value =
            goal.target_amount;


        document.getElementById(
            "goalCurrentAmount"
        ).value =
            goal.current_amount;


        document.getElementById(
            "goalDeadline"
        ).value =
            goal.deadline
                ? convertToDateTimeLocal(
                    goal.deadline
                )
                : "";


        document.getElementById(
            "goalDescription"
        ).value =
            goal.description || "";


        const form =
            document.getElementById(
                "goalForm"
            );


        form.dataset.editingId =
            id;


        document.getElementById(
            "goalModalTitle"
        ).textContent =
            "Edit Savings Goal";


        document.getElementById(
            "goalMessage"
        ).textContent =
            "";


        document.getElementById(
            "goalModal"
        ).classList.add(
            "show"
        );

    } catch (error) {

        console.error(
            "Edit goal error:",
            error
        );


        alert(error.message);
    }
}


/* =========================
   DELETE GOAL
========================= */

async function deleteGoal(id) {

    const confirmed =
        confirm(
            "Are you sure you want to delete this savings goal?"
        );


    if (!confirmed) {
        return;
    }


    try {

        const response =
            await fetch(
                `${API_URL}/savings-goals/${id}`,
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
                "Failed to delete savings goal"
            );
        }


        await loadGoals();

    } catch (error) {

        console.error(
            "Delete goal error:",
            error
        );


        alert(error.message);
    }
}


/* =========================
   MODAL
========================= */

function openAddGoalModal() {

    const form =
        document.getElementById(
            "goalForm"
        );


    form.reset();


    delete form.dataset.editingId;


    document.getElementById(
        "goalCurrentAmount"
    ).value =
        "0";


    document.getElementById(
        "goalModalTitle"
    ).textContent =
        "Add Savings Goal";


    document.getElementById(
        "goalMessage"
    ).textContent =
        "";


    document.getElementById(
        "goalModal"
    ).classList.add(
        "show"
    );
}


function closeGoalModal() {

    const form =
        document.getElementById(
            "goalForm"
        );


    form.reset();


    delete form.dataset.editingId;


    document.getElementById(
        "goalCurrentAmount"
    ).value =
        "0";


    document.getElementById(
        "goalModalTitle"
    ).textContent =
        "Add Savings Goal";


    document.getElementById(
        "goalMessage"
    ).textContent =
        "";


    document.getElementById(
        "goalModal"
    ).classList.remove(
        "show"
    );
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

    return String(
        value ?? ""
    )
        .replace(
            /&/g,
            "&amp;"
        )
        .replace(
            /</g,
            "&lt;"
        )
        .replace(
            />/g,
            "&gt;"
        )
        .replace(
            /"/g,
            "&quot;"
        )
        .replace(
            /'/g,
            "&#039;"
        );
}


/* =========================
   LOGOUT
========================= */

function logout() {

    localStorage.removeItem(
        "smartspend_token"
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
            "openAddGoal"
        ).addEventListener(
            "click",
            openAddGoalModal
        );


        document.getElementById(
            "closeGoalModal"
        ).addEventListener(
            "click",
            closeGoalModal
        );


        document.getElementById(
            "cancelGoal"
        ).addEventListener(
            "click",
            closeGoalModal
        );


        document.getElementById(
            "goalForm"
        ).addEventListener(
            "submit",
            saveGoal
        );


        document.getElementById(
            "logoutButton"
        ).addEventListener(
            "click",
            logout
        );


        await loadGoals();
    }
);