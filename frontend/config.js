// ======================================================
// SmartSpend - shared settings
//
// Every page loads this file first, so the API address is
// written in ONE place instead of in every script.
// ======================================================

const API_URL = (function () {

    // 1. Manual override. Add this line to a page (before config.js) to
    //    point the website at a different server:
    //        <script>window.SMARTSPEND_API_URL = "https://api.example.com";</script>
    if (window.SMARTSPEND_API_URL) {
        return window.SMARTSPEND_API_URL.replace(/\/+$/, "");
    }

    // 2. Opened through the API server itself (http://127.0.0.1:8000/app/):
    //    use the same address, so it also works on a deployed server.
    if (
        (location.protocol === "http:" || location.protocol === "https:") &&
        location.pathname.startsWith("/app/")
    ) {
        return location.origin;
    }

    // 3. Opened as a plain file or from a separate dev server (Live Server).
    return "http://127.0.0.1:8000";

})();
