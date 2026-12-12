const API_BASE = API_URL;   // defined in config.js

document.addEventListener("DOMContentLoaded", () => {

    const token = sessionStorage.getItem("smartspend_token");

    // Settings page requires authentication
    if (!token) {
        window.location.href = "login.html";
        return;
    }

    const profileForm = document.getElementById("profile-form");
    const passwordForm = document.getElementById("password-form");

    const nameInput = document.getElementById("name");
    const emailInput = document.getElementById("email");
    const currencyInput = document.getElementById("currency");

    const accountId = document.getElementById("account-id");
    const accountEmail = document.getElementById("account-email");

    const profileMessage = document.getElementById("profile-message");
    const passwordMessage = document.getElementById("password-message");

    const logoutLink = document.getElementById("logout-link");


    // ---------------------------------------------
    // Show Message
    // ---------------------------------------------

    function showMessage(element, message, success = true) {

        element.textContent = message;

        element.style.color = success
            ? "green"
            : "red";
    }


    // ---------------------------------------------
    // Load Profile
    // ---------------------------------------------

    async function loadProfile() {

        try {

            const response = await fetch(
                `${API_BASE}/auth/me`,
                {
                    method: "GET",
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            );


            if (response.status === 401) {

                sessionStorage.removeItem(
                    "smartspend_token"
                );

                sessionStorage.clear();

                window.location.href = "login.html";

                return;
            }


            if (!response.ok) {

                throw new Error(
                    "Unable to load profile."
                );
            }


            const user = await response.json();


            nameInput.value = user.name;
            emailInput.value = user.email;
            currencyInput.value = user.currency;

            accountId.textContent = user.id;
            accountEmail.textContent = user.email;


        } catch (error) {

            console.error(
                "Settings profile error:",
                error
            );

            showMessage(
                profileMessage,
                "Unable to load your profile.",
                false
            );
        }
    }


    // ---------------------------------------------
    // Update Profile
    // ---------------------------------------------

    profileForm.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();

            profileMessage.textContent = "";


            const name = nameInput.value.trim();
            const email = emailInput.value.trim();
            const currency = currencyInput.value;


            if (!name || !email || !currency) {

                showMessage(
                    profileMessage,
                    "Please fill in all fields.",
                    false
                );

                return;
            }


            try {

                const response = await fetch(
                    `${API_BASE}/auth/me`,
                    {
                        method: "PUT",

                        headers: {
                            "Content-Type":
                                "application/json",

                            "Authorization":
                                `Bearer ${token}`
                        },

                        body: JSON.stringify({
                            name,
                            email,
                            currency
                        })
                    }
                );


                if (response.status === 401) {

                    sessionStorage.removeItem(
                        "smartspend_token"
                    );

                    sessionStorage.clear();

                    window.location.href =
                        "login.html";

                    return;
                }


                const data =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        data.detail ||
                        "Failed to update profile."
                    );
                }


                nameInput.value = data.name;
                emailInput.value = data.email;
                currencyInput.value =
                    data.currency;

                accountEmail.textContent =
                    data.email;


                showMessage(
                    profileMessage,
                    "Profile updated successfully.",
                    true
                );


            } catch (error) {

                console.error(
                    "Profile update error:",
                    error
                );

                showMessage(
                    profileMessage,
                    error.message ||
                    "Failed to update profile.",
                    false
                );
            }
        }
    );


    // ---------------------------------------------
    // Change Password
    // ---------------------------------------------

    passwordForm.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();

            passwordMessage.textContent = "";


            const currentPassword =
                document.getElementById(
                    "current-password"
                ).value;

            const newPassword =
                document.getElementById(
                    "new-password"
                ).value;

            const confirmPassword =
                document.getElementById(
                    "confirm-password"
                ).value;


            if (newPassword !== confirmPassword) {

                showMessage(
                    passwordMessage,
                    "New passwords do not match.",
                    false
                );

                return;
            }


            if (newPassword.length < 8) {

                showMessage(
                    passwordMessage,
                    "New password must contain at least 8 characters.",
                    false
                );

                return;
            }


            try {

                const response = await fetch(
                    `${API_BASE}/auth/me/password`,
                    {
                        method: "PUT",

                        headers: {
                            "Content-Type":
                                "application/json",

                            "Authorization":
                                `Bearer ${token}`
                        },

                        body: JSON.stringify({
                            current_password:
                                currentPassword,

                            new_password:
                                newPassword
                        })
                    }
                );


                if (response.status === 401) {

                    sessionStorage.removeItem(
                        "smartspend_token"
                    );

                    sessionStorage.clear();

                    window.location.href =
                        "login.html";

                    return;
                }


                const data =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        data.detail ||
                        "Failed to change password."
                    );
                }


                passwordForm.reset();


                showMessage(
                    passwordMessage,
                    "Password changed successfully.",
                    true
                );


            } catch (error) {

                console.error(
                    "Password change error:",
                    error
                );

                showMessage(
                    passwordMessage,
                    error.message ||
                    "Failed to change password.",
                    false
                );
            }
        }
    );


    // ---------------------------------------------
    // Logout
    // ---------------------------------------------

    if (logoutLink) {

        logoutLink.addEventListener(
            "click",
            (event) => {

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


    // ---------------------------------------------
    // Load User
    // ---------------------------------------------

    loadProfile();

});