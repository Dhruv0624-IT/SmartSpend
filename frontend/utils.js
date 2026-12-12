// ======================================================
// SmartSpend - shared helper functions
// ======================================================

// Makes text safe to put inside innerHTML, so something a user typed
// (for example a merchant called "<script>...") can never run as code.
function escapeHtml(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Older scripts call it with this spelling.
function escapeHTML(value) {
    return escapeHtml(value);
}

// The login token saved by login.html
function getAuthToken() {
    return localStorage.getItem("smartspend_token");
}

// Sends the user back to the login page and forgets the token.
function redirectToLogin() {
    localStorage.removeItem("smartspend_token");
    window.location.href = "login.html";
}
