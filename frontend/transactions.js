const API_URL = "http://127.0.0.1:8000";


// ========================================
// LOAD TRANSACTIONS
// ========================================

async function loadTransactions() {

    const token =
        localStorage.getItem("smartspend_token");


    if (!token) {

        window.location.href = "login.html";

        return;
    }


    try {

        const response =
            await fetch(
                `${API_URL}/transactions/`,
                {
                    method: "GET",

                    headers: {
                        "Authorization":
                            `Bearer ${token}`
                    }
                }
            );


        if (response.status === 401) {

            localStorage.removeItem(
                "smartspend_token"
            );

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            throw new Error(
                `Transaction API error: ${response.status}`
            );
        }


        const transactions =
            await response.json();


        console.log(
            "Transactions:",
            transactions
        );


        // Load categories
        const categories =
            await loadCategories();


        console.log(
            "Categories:",
            categories
        );


        // Display transactions
        displayTransactions(
            transactions,
            categories
        );


        // Update summary
        updateTransactionSummary(
            transactions
        );

    }


    catch (error) {

        console.error(
            "Unable to load transactions:",
            error
        );


        document.getElementById(
            "transaction-table-body"
        ).innerHTML = `

            <tr>

                <td colspan="7">
                    Unable to load transactions.
                </td>

            </tr>

        `;
    }
}


// ========================================
// LOAD CATEGORIES
// ========================================

async function loadCategories() {

    const token =
        localStorage.getItem(
            "smartspend_token"
        );


    try {

        const response =
            await fetch(
                `${API_URL}/categories`,
                {
                    method: "GET",

                    headers: {
                        "Authorization":
                            `Bearer ${token}`
                    }
                }
            );


        if (response.status === 401) {

            localStorage.removeItem(
                "smartspend_token"
            );

            window.location.href =
                "login.html";

            return [];
        }


        if (!response.ok) {

            console.error(
                "Category API error:",
                response.status
            );

            return [];
        }


        const categories =
            await response.json();


        // Populate category dropdown
        populateCategoryDropdown(
            categories
        );


        return categories || [];

    }


    catch (error) {

        console.error(
            "Unable to load categories:",
            error
        );

        return [];
    }
}


// ========================================
// POPULATE CATEGORY DROPDOWN
// ========================================

function populateCategoryDropdown(
    categories
) {

    const select =
        document.getElementById(
            "transactionCategory"
        );


    if (!select) {
        return;
    }


    select.innerHTML = `
        <option value="">
            Select category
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
}


// ========================================
// CATEGORY REQUIREMENT
// ========================================

function updateCategoryRequirement() {

    const type =
        document.getElementById(
            "transactionType"
        );


    const category =
        document.getElementById(
            "transactionCategory"
        );


    if (!type || !category) {
        return;
    }


    if (type.value === "expense") {

        category.required = true;

    }

    else {

        category.required = false;

    }
}


// ========================================
// DISPLAY TRANSACTIONS
// ========================================

function displayTransactions(
    transactions,
    categories = []
) {

    const tableBody =
        document.getElementById(
            "transaction-table-body"
        );


    if (
        !transactions ||
        transactions.length === 0
    ) {

        tableBody.innerHTML = `

            <tr>

                <td colspan="7">
                    No transactions found.
                </td>

            </tr>

        `;

        return;
    }


    tableBody.innerHTML = "";


    // Create category lookup
    const categoryMap = {};


    categories.forEach(
        category => {

            categoryMap[
                category.id
            ] =
                category.name;

        }
    );


    // Display each transaction
    transactions.forEach(
        transaction => {

            const row =
                document.createElement(
                    "tr"
                );


            const typeClass =
                transaction.transaction_type ===
                "income"
                    ? "income-text"
                    : "expense-text";


            const categoryName =
                categoryMap[
                    transaction.category_id
                ] || "-";


            row.innerHTML = `

                <td>
                    ${formatDate(
                        transaction.transaction_date
                    )}
                </td>


                <td>
                    ${escapeHTML(
                        transaction.description || "-"
                    )}
                </td>


                <td>
                    ${escapeHTML(
                        categoryName
                    )}
                </td>


                <td class="${typeClass}">
                    ${capitalize(
                        transaction.transaction_type
                    )}
                </td>


                <td class="${typeClass}">
                    ${formatCurrency(
                        transaction.amount
                    )}
                </td>


                <td>
                    ${escapeHTML(
                        transaction.payment_method || "-"
                    )}
                </td>


                <td class="transaction-actions">

                    <button
                        class="edit-button"
                        onclick="editTransaction(${transaction.id})">

                        Edit

                    </button>


                    <button
                        class="delete-button"
                        onclick="deleteTransaction(${transaction.id})">

                        Delete

                    </button>

                </td>

            `;


            tableBody.appendChild(
                row
            );

        }
    );
}


// ========================================
// TRANSACTION SUMMARY
// ========================================

function updateTransactionSummary(
    transactions
) {

    let totalIncome = 0;

    let totalExpenses = 0;


    transactions.forEach(
        transaction => {

            const amount =
                Number(
                    transaction.amount
                );


            if (
                transaction.transaction_type ===
                "income"
            ) {

                totalIncome += amount;

            }


            else if (
                transaction.transaction_type ===
                "expense"
            ) {

                totalExpenses += amount;

            }

        }
    );


    const balance =
        totalIncome -
        totalExpenses;


    document.getElementById(
        "transaction-total"
    ).textContent =
        transactions.length;


    document.getElementById(
        "transaction-income"
    ).textContent =
        formatCurrency(
            totalIncome
        );


    document.getElementById(
        "transaction-expenses"
    ).textContent =
        formatCurrency(
            totalExpenses
        );


    document.getElementById(
        "transaction-balance"
    ).textContent =
        formatCurrency(
            balance
        );
}


// ========================================
// ADD / UPDATE TRANSACTION
// ========================================

async function addTransaction(
    event
) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "smartspend_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;
    }


    const form =
        document.getElementById(
            "transactionForm"
        );


    // If this exists, we are editing
    const editingId =
        form.dataset.editingId;


    const categoryValue =
        document.getElementById(
            "transactionCategory"
        ).value;


    const transactionData = {

        amount:
            Number(
                document.getElementById(
                    "transactionAmount"
                ).value
            ),


        transaction_type:
            document.getElementById(
                "transactionType"
            ).value,


        category_id:
            categoryValue
                ? Number(categoryValue)
                : null,


        transaction_date:
            document.getElementById(
                "transactionDate"
            ).value,


        description:
            document.getElementById(
                "transactionDescription"
            ).value ||
            null,


        merchant:
            document.getElementById(
                "transactionMerchant"
            ).value ||
            null,


        payment_method:
            document.getElementById(
                "transactionPayment"
            ).value ||
            null,


        is_recurring:
            false

    };


    const message =
        document.getElementById(
            "transactionMessage"
        );


    try {

        // ========================================
        // EDIT EXISTING TRANSACTION
        // ========================================

        if (editingId) {

            console.log(
                "Updating transaction:",
                editingId
            );


            const response =
                await fetch(
                    `${API_URL}/transactions/${editingId}`,
                    {
                        method: "PUT",

                        headers: {

                            "Content-Type":
                                "application/json",

                            "Authorization":
                                `Bearer ${token}`

                        },

                        body:
                            JSON.stringify(
                                transactionData
                            )
                    }
                );


            const data =
                await response.json();


            if (response.status === 401) {

                localStorage.removeItem(
                    "smartspend_token"
                );

                window.location.href =
                    "login.html";

                return;
            }


            if (!response.ok) {

                let errorMessage =
                    "Unable to update transaction.";


                if (data.detail) {

                    if (
                        typeof data.detail ===
                        "string"
                    ) {

                        errorMessage =
                            data.detail;

                    }

                    else {

                        errorMessage =
                            JSON.stringify(
                                data.detail
                            );
                    }
                }


                message.textContent =
                    errorMessage;

                return;
            }


            console.log(
                "Transaction updated:",
                data
            );


            message.textContent =
                "Transaction updated successfully.";


            // Remove edit mode
            form.removeAttribute(
                "data-editing-id"
            );


            form.reset();


            updateCategoryRequirement();


            setTimeout(
                () => {

                    closeTransactionModal();

                    message.textContent =
                        "";

                    loadTransactions();

                },
                800
            );


            return;
        }


        // ========================================
        // ADD NEW TRANSACTION
        // ========================================

        console.log(
            "Creating new transaction"
        );


        const response =
            await fetch(
                `${API_URL}/transactions/`,
                {
                    method: "POST",

                    headers: {

                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${token}`

                    },

                    body:
                        JSON.stringify(
                            transactionData
                        )
                }
            );


        const data =
            await response.json();


        if (response.status === 401) {

            localStorage.removeItem(
                "smartspend_token"
            );

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            let errorMessage =
                "Unable to add transaction.";


            if (data.detail) {

                if (
                    typeof data.detail ===
                    "string"
                ) {

                    errorMessage =
                        data.detail;

                }

                else {

                    errorMessage =
                        JSON.stringify(
                            data.detail
                        );
                }
            }


            message.textContent =
                errorMessage;

            return;
        }


        console.log(
            "Transaction created:",
            data
        );


        message.textContent =
            "Transaction added successfully.";


        form.reset();


        updateCategoryRequirement();


        setTimeout(
            () => {

                closeTransactionModal();

                message.textContent =
                    "";

                loadTransactions();

            },
            800
        );

    }


    catch (error) {

        console.error(
            "Transaction save error:",
            error
        );


        message.textContent =
            "Something went wrong while saving the transaction.";
    }
}


// ========================================
// EDIT TRANSACTION
// ========================================

async function editTransaction(
    transactionId
) {

    const token =
        localStorage.getItem(
            "smartspend_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;
    }


    try {

        const response =
            await fetch(
                `${API_URL}/transactions/${transactionId}`,
                {
                    method: "GET",

                    headers: {
                        "Authorization":
                            `Bearer ${token}`
                    }
                }
            );


        if (response.status === 401) {

            localStorage.removeItem(
                "smartspend_token"
            );

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            throw new Error(
                `Unable to load transaction: ${response.status}`
            );
        }


        const transaction =
            await response.json();


        console.log(
            "Editing transaction:",
            transaction
        );


        // ========================================
        // FILL FORM
        // ========================================

        document.getElementById(
            "transactionAmount"
        ).value =
            transaction.amount;


        document.getElementById(
            "transactionType"
        ).value =
            transaction.transaction_type;


        document.getElementById(
            "transactionCategory"
        ).value =
            transaction.category_id || "";


        document.getElementById(
            "transactionDescription"
        ).value =
            transaction.description ||
            "";


        document.getElementById(
            "transactionMerchant"
        ).value =
            transaction.merchant ||
            "";


        document.getElementById(
            "transactionPayment"
        ).value =
            transaction.payment_method ||
            "";


        // ========================================
        // CONVERT DATE FOR DATETIME-LOCAL
        // ========================================

        const date =
            new Date(
                transaction.transaction_date
            );


        const localDate =
            new Date(
                date.getTime() -
                date.getTimezoneOffset() *
                60000
            )
            .toISOString()
            .slice(
                0,
                16
            );


        document.getElementById(
            "transactionDate"
        ).value =
            localDate;


        // ========================================
        // STORE ID IN FORM
        // ========================================

        const form =
            document.getElementById(
                "transactionForm"
            );


        form.dataset.editingId =
            transactionId;


        // Update category requirement
        updateCategoryRequirement();


        // Change modal title
        const modalTitle =
            document.getElementById(
                "transactionModalTitle"
            );


        if (modalTitle) {

            modalTitle.textContent =
                "Edit Transaction";

        }


        console.log(
            "Edit mode enabled for transaction:",
            transactionId
        );


        // Open modal
        openTransactionModal();

    }


    catch (error) {

        console.error(
            "Edit transaction error:",
            error
        );


        alert(
            "Unable to load transaction."
        );
    }
}


// ========================================
// DELETE TRANSACTION
// ========================================

async function deleteTransaction(
    transactionId
) {

    const token =
        localStorage.getItem(
            "smartspend_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;
    }


    const confirmed =
        confirm(
            "Are you sure you want to delete this transaction?"
        );


    if (!confirmed) {
        return;
    }


    try {

        const response =
            await fetch(
                `${API_URL}/transactions/${transactionId}`,
                {
                    method: "DELETE",

                    headers: {
                        "Authorization":
                            `Bearer ${token}`
                    }
                }
            );


        if (response.status === 401) {

            localStorage.removeItem(
                "smartspend_token"
            );

            window.location.href =
                "login.html";

            return;
        }


        if (!response.ok) {

            const data =
                await response.json();


            throw new Error(
                data.detail ||
                `Delete failed: ${response.status}`
            );
        }


        alert(
            "Transaction deleted successfully."
        );


        loadTransactions();

    }


    catch (error) {

        console.error(
            "Delete transaction error:",
            error
        );


        alert(
            "Unable to delete transaction."
        );
    }
}


// ========================================
// OPEN TRANSACTION MODAL
// ========================================

function openTransactionModal() {

    document.getElementById(
        "transactionModal"
    ).classList.add(
        "show"
    );
}


// ========================================
// CLOSE TRANSACTION MODAL
// ========================================

function closeTransactionModal() {

    const modal =
        document.getElementById(
            "transactionModal"
        );


    modal.classList.remove(
        "show"
    );


    const form =
        document.getElementById(
            "transactionForm"
        );


    // Remove edit mode
    form.removeAttribute(
        "data-editing-id"
    );


    // Reset modal title
    const modalTitle =
        document.getElementById(
            "transactionModalTitle"
        );


    if (modalTitle) {

        modalTitle.textContent =
            "Add Transaction";

    }
}


// ========================================
// FORMAT CURRENCY
// ========================================

function formatCurrency(
    amount
) {

    return new Intl.NumberFormat(
        "en-IN",
        {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 2
        }
    ).format(amount);
}


// ========================================
// FORMAT DATE
// ========================================

function formatDate(
    dateValue
) {

    const date =
        new Date(
            dateValue
        );


    return date.toLocaleDateString(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric"
        }
    );
}


// ========================================
// CAPITALIZE
// ========================================

function capitalize(
    value
) {

    if (!value) {
        return "";
    }


    return (
        value.charAt(0).toUpperCase()
        +
        value.slice(1)
    );
}


// ========================================
// HTML ESCAPING
// ========================================

function escapeHTML(
    value
) {

    const div =
        document.createElement(
            "div"
        );


    div.textContent =
        value;


    return div.innerHTML;
}


// ========================================
// PAGE START
// ========================================

document.addEventListener(
    "DOMContentLoaded",
    () => {

        // Load transactions
        loadTransactions();


        // ========================================
        // ADD TRANSACTION BUTTON
        // ========================================

        document.getElementById(
            "openAddTransaction"
        ).addEventListener(
            "click",
            () => {

                const form =
                    document.getElementById(
                        "transactionForm"
                    );


                // Make sure Add mode is active
                form.removeAttribute(
                    "data-editing-id"
                );


                // Reset form
                form.reset();


                // Reset modal title
                const modalTitle =
                    document.getElementById(
                        "transactionModalTitle"
                    );


                if (modalTitle) {

                    modalTitle.textContent =
                        "Add Transaction";

                }


                // Update category requirement
                updateCategoryRequirement();


                openTransactionModal();

            }
        );


        // ========================================
        // CLOSE MODAL
        // ========================================

        document.getElementById(
            "closeTransactionModal"
        ).addEventListener(
            "click",
            closeTransactionModal
        );


        // ========================================
        // TRANSACTION TYPE CHANGE
        // ========================================

        document.getElementById(
            "transactionType"
        ).addEventListener(
            "change",
            updateCategoryRequirement
        );


        // ========================================
        // FORM SUBMIT
        // ========================================

        document.getElementById(
            "transactionForm"
        ).addEventListener(
            "submit",
            addTransaction
        );


        // Initial category requirement
        updateCategoryRequirement();

    }
);