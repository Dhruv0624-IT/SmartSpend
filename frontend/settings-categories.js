// ======================================================
// Settings page: manage categories (add, rename, delete)
// ======================================================

(function () {

    const list = document.getElementById("category-manager-list");
    const form = document.getElementById("category-form");
    const message = document.getElementById("category-message");

    if (!list || !form) {
        return;
    }

    function say(text, success = true) {
        message.textContent = text;
        message.style.color = success ? "#15803d" : "#b91c1c";
    }

    async function api(path, options = {}) {

        const token = getAuthToken();

        if (!token) {
            redirectToLogin();
            throw new Error("Not logged in");
        }

        const response = await fetch(`${API_URL}${path}`, {
            ...options,
            headers: {
                "Authorization": `Bearer ${token}`,
                ...(options.body ? { "Content-Type": "application/json" } : {}),
            },
        });

        if (response.status === 401) {
            redirectToLogin();
            throw new Error("Session expired");
        }

        if (!response.ok) {

            let detail = `Request failed (${response.status})`;

            try {
                const data = await response.json();

                if (typeof data.detail === "string") {
                    detail = data.detail;
                } else if (Array.isArray(data.detail) && data.detail[0]) {
                    detail = data.detail[0].msg;
                }
            } catch (ignored) { /* keep the default text */ }

            throw new Error(detail);
        }

        return response.status === 204 ? null : response.json();
    }

    function renderGroup(title, items) {

        if (!items.length) {
            return "";
        }

        return `
            <h3 class="category-group-title">${escapeHtml(title)}</h3>
            ${items.map(category => `
                <div class="category-manager-item">
                    <span class="category-manager-name">
                        ${escapeHtml(category.icon || "")} ${escapeHtml(category.name)}
                    </span>
                    <span class="category-manager-actions">
                        <button type="button" class="link-button"
                                data-action="rename" data-id="${category.id}">Rename</button>
                        <button type="button" class="link-button danger"
                                data-action="delete" data-id="${category.id}">Delete</button>
                    </span>
                </div>
            `).join("")}
        `;
    }

    let categories = [];

    async function loadCategoriesList() {

        try {

            categories = await api("/categories/");

            if (!categories.length) {
                list.innerHTML = "<p>No categories yet. Add one above or use “Add standard categories”.</p>";
                return;
            }

            list.innerHTML =
                renderGroup("Expense categories", categories.filter(c => c.type !== "income")) +
                renderGroup("Income categories", categories.filter(c => c.type === "income"));

        } catch (error) {
            list.innerHTML = `<p>Could not load categories: ${escapeHtml(error.message)}</p>`;
        }
    }

    form.addEventListener("submit", async event => {

        event.preventDefault();

        const icon = document.getElementById("categoryIcon").value.trim();

        try {

            await api("/categories/", {
                method: "POST",
                body: JSON.stringify({
                    name: document.getElementById("categoryName").value.trim(),
                    type: document.getElementById("categoryType").value,
                    icon: icon || null,
                }),
            });

            form.reset();
            say("Category added.");
            await loadCategoriesList();

        } catch (error) {
            say(error.message, false);
        }
    });

    document.getElementById("addDefaultCategories").addEventListener("click", async () => {

        try {

            const added = await api("/categories/defaults", { method: "POST" });

            say(
                added.length
                    ? `Added ${added.length} standard categories.`
                    : "You already have all the standard categories."
            );

            await loadCategoriesList();

        } catch (error) {
            say(error.message, false);
        }
    });

    list.addEventListener("click", async event => {

        const button = event.target.closest("button[data-action]");

        if (!button) {
            return;
        }

        const category = categories.find(c => c.id === Number(button.dataset.id));

        if (!category) {
            return;
        }

        try {

            if (button.dataset.action === "rename") {

                const name = window.prompt("New name for this category:", category.name);

                if (name === null || !name.trim() || name.trim() === category.name) {
                    return;
                }

                await api(`/categories/${category.id}`, {
                    method: "PUT",
                    body: JSON.stringify({ name: name.trim() }),
                });

                say("Category renamed.");

            } else {

                const sure = window.confirm(
                    `Delete the category “${category.name}”?\n\n` +
                    "Its transactions will stay but become Uncategorized, " +
                    "and any budgets for this category will also be deleted."
                );

                if (!sure) {
                    return;
                }

                await api(`/categories/${category.id}`, { method: "DELETE" });

                say("Category deleted.");
            }

            await loadCategoriesList();

        } catch (error) {
            say(error.message, false);
        }
    });

    loadCategoriesList();

})();
