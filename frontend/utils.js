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

// The login token is kept in sessionStorage, so closing the browser (or the
// tab) logs you out and the next visit starts at the login page.
// Older versions kept it in localStorage; forget that copy.
try {
    localStorage.removeItem("smartspend_token");
} catch (error) {
    // storage can be blocked; nothing to clean then
}

// The login token saved by login.html
function getAuthToken() {
    return sessionStorage.getItem("smartspend_token");
}

// Sends the user back to the login page and forgets the token.
function redirectToLogin() {
    sessionStorage.removeItem("smartspend_token");
    window.location.href = "login.html";
}
