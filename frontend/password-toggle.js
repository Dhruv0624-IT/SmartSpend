// ======================================================
// Adds a small "eye" button to every password box so the
// password can be shown or hidden while typing.
// ======================================================

(function () {

    const EYE = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" ' +
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';

    const EYE_OFF = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" ' +
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<path d="M17.94 17.94A10.9 10.9 0 0 1 12 19c-7 0-11-7-11-7a19.8 19.8 0 0 1 5.06-5.94"/>' +
        '<path d="M9.9 4.24A10.4 10.4 0 0 1 12 4c7 0 11 7 11 7a19.9 19.9 0 0 1-3.17 4.19"/>' +
        '<path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

    function addToggle(input) {

        if (input.dataset.hasToggle) {
            return;
        }

        input.dataset.hasToggle = "true";

        const wrapper = document.createElement("div");
        wrapper.className = "password-field";

        input.parentNode.insertBefore(wrapper, input);
        wrapper.appendChild(input);

        const button = document.createElement("button");

        button.type = "button";
        button.className = "password-toggle";
        button.innerHTML = EYE;
        button.setAttribute("aria-label", "Show password");
        button.setAttribute("aria-pressed", "false");

        button.addEventListener("click", () => {

            const show = input.type === "password";

            input.type = show ? "text" : "password";
            button.innerHTML = show ? EYE_OFF : EYE;
            button.setAttribute("aria-label", show ? "Hide password" : "Show password");
            button.setAttribute("aria-pressed", String(show));
        });

        wrapper.appendChild(button);
    }

    document.addEventListener("DOMContentLoaded", () => {
        document.querySelectorAll('input[type="password"]').forEach(addToggle);
    });

})();
