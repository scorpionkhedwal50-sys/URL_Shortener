
const API_BASE = "";

const state = {
    accessToken: null,
    refreshToken: null,
    user: null,
    isRegistering: false
};

// =============================
// DOM helpers
// =============================

const $ = (id) => document.getElementById(id);

function showMessage(element, text, type = "info") {
    if (!element) return;

    element.textContent = text;
    element.dataset.type = type;
}

function setAuthenticatedUI() {
    const authenticated = Boolean(state.accessToken && state.user);

    $("user-email").textContent = state.user?.email || "Guest";
    $("user-status").textContent = authenticated
        ? "Logged in"
        : "Browsing anonymously";

    $("auth-button").textContent = authenticated ? "Logout" : "Login / Register";

    $("admin-nav").classList.toggle(
        "hidden",
        state.user?.role !== "admin"
    );
}

// =============================
// API helper
// =============================

async function apiRequest(
    endpoint,
    options = {},
    retry = true
) {
    const headers = {
        ...(options.headers || {})
    };

    if (options.body && !(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    if (state.accessToken) {
        headers.Authorization = `Bearer ${state.accessToken}`;
    }

    let response = await fetch(API_BASE + endpoint, {
        ...options,
        headers
    });

    if (
        response.status === 401 &&
        retry &&
        state.refreshToken &&
        endpoint !== "/api/auth/refresh"
    ) {
        const refreshed = await refreshAccessToken();

        if (refreshed) {
            return apiRequest(endpoint, options, false);
        }
    }

    return response;
}

// =============================
// Authentication
// =============================

async function registerUser(email, password) {
    const response = await apiRequest("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password })
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || "Registration failed");
    }

    return data;
}

async function loginUser(email, password) {
    const response = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password })
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || "Login failed");
    }

    state.accessToken = data.access_token;
    state.refreshToken = data.refresh_token;

    await loadProfile();

    setAuthenticatedUI();
}

async function refreshAccessToken() {
    if (!state.refreshToken) return false;

    try {
        const response = await fetch("/api/auth/refresh", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                refresh_token: state.refreshToken
            })
        });

        if (!response.ok) {
            clearSession();
            return false;
        }

        const data = await response.json();

        state.accessToken = data.access_token;
        state.refreshToken = data.refresh_token;

        return true;

    } catch {
        return false;
    }
}

async function logoutUser() {
    try {
        if (state.refreshToken) {
            await fetch("/api/auth/logout", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    refresh_token: state.refreshToken
                })
            });
        }
    } finally {
        clearSession();
    }
}

function clearSession() {
    state.accessToken = null;
    state.refreshToken = null;
    state.user = null;

    setAuthenticatedUI();
    navigateTo("dashboard");
}

// =============================
// User profile
// =============================

async function loadProfile() {
    const response = await apiRequest("/api/users/me");

    if (!response.ok) {
        throw new Error("Unable to load user profile");
    }

    state.user = await response.json();
}

// =============================
// Navigation
// =============================

const pageTitles = {
    dashboard: ["Dashboard", "Create and manage your short links."],
    "my-urls": ["My URLs", "Manage your shortened links."],
    analytics: ["Analytics", "View your URL statistics."],
    profile: ["Profile", "Manage your account and security."],
    admin: ["Administration", "Platform-wide analytics."]
};

function navigateTo(section) {
    if (section === "admin" && state.user?.role !== "admin") {
        return;
    }

    if (
        ["my-urls", "analytics", "profile"].includes(section) &&
        !state.user
    ) {
        $("auth-modal").classList.remove("hidden");
        return;
    }

    document.querySelectorAll(".page-section").forEach(page => {
        page.classList.add("hidden");
        page.classList.remove("active");
    });

    document.querySelectorAll(".nav-item").forEach(button => {
        button.classList.remove("active");
    });

    const page = $(section);
    if (!page) return;

    page.classList.remove("hidden");
    page.classList.add("active");

    const navButton = document.querySelector(
        `.nav-item[data-section="${section}"]`
    );

    navButton?.classList.add("active");

    $("page-title").textContent = pageTitles[section][0];
    $("page-subtitle").textContent = pageTitles[section][1];

    if (section === "my-urls") loadMyUrls();
    if (section === "analytics") loadMyAnalytics();
    if (section === "profile") loadProfile();
    if (section === "admin") loadAdminAnalytics();
}

// =============================
// Event listeners
// =============================

document.querySelectorAll(".nav-item").forEach(button => {
    button.addEventListener("click", () => {
        navigateTo(button.dataset.section);
    });
});

$("auth-button").addEventListener("click", async () => {
    if (state.user) {
        await logoutUser();
    } else {
        $("auth-modal").classList.remove("hidden");
    }
});

$("close-auth").addEventListener("click", () => {
    $("auth-modal").classList.add("hidden");
});

$("toggle-auth-mode").addEventListener("click", () => {
    state.isRegistering = !state.isRegistering;

    $("auth-title").textContent = state.isRegistering
        ? "Create Account"
        : "Login";

    $("auth-submit").textContent = state.isRegistering
        ? "Register"
        : "Login";

    $("toggle-auth-mode").textContent = state.isRegistering
        ? "Already have an account? Login"
        : "Don't have an account? Register";

    showMessage($("auth-message"), "");
});

$("auth-form").addEventListener("submit", async event => {
    event.preventDefault();

    const email = $("auth-email").value.trim();
    const password = $("auth-password").value;

    try {
        if (state.isRegistering) {
            await registerUser(email, password);
            state.isRegistering = false;

            $("auth-title").textContent = "Login";
            $("auth-submit").textContent = "Login";
            $("toggle-auth-mode").textContent =
                "Don't have an account? Register";

            showMessage(
                $("auth-message"),
                "Registration successful. Please log in.",
                "success"
            );

            return;
        }

        await loginUser(email, password);

        $("auth-modal").classList.add("hidden");
        $("auth-form").reset();

        navigateTo("dashboard");

    } catch (error) {
        showMessage($("auth-message"), error.message, "error");
    }
});

// =============================
// Initial UI
// =============================

setAuthenticatedUI();
navigateTo("dashboard");


// =============================
// URL creation
// =============================

$("shorten-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const originalUrl = $("original-url").value.trim();
    const customAlias = $("custom-alias").value.trim();
    const expiresAt = $("expires-at").value;

    const payload = {
        original_url: originalUrl
    };

    if (customAlias) {
        payload.custom_alias = customAlias;
    }

    if (expiresAt) {
        payload.expires_at = new Date(expiresAt).toISOString();
    }

    showMessage($("message"), "Creating your short URL...");

    $("result").classList.add("hidden");

    try {
        const response = await apiRequest("/api/shorten", {
            method: "POST",
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to shorten URL");
        }

        $("short-url").href = data.short_url;
        $("short-url").textContent = data.short_url;

        $("result").classList.remove("hidden");

        showMessage($("message"), "URL created successfully!", "success");

        $("shorten-form").reset();

        if (state.user) {
            await loadMyUrls();
            await loadMyAnalytics();
        }

    } catch (error) {
        showMessage($("message"), error.message, "error");
    }
});


// =============================
// Copy short URL
// =============================

$("copy-button").addEventListener("click", async () => {
    try {
        await navigator.clipboard.writeText($("short-url").href);
        showMessage($("message"), "Copied to clipboard!", "success");
    } catch {
        showMessage($("message"), "Unable to copy URL.", "error");
    }
});


// =============================
// Load user's URLs
// =============================

async function loadMyUrls() {
    const container = $("urls-container");

    container.textContent = "Loading your URLs...";

    try {
        const response = await apiRequest("/api/users/my-urls");

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load URLs");
        }

        container.replaceChildren();

        if (!data.length) {
            container.textContent = "You haven't created any URLs yet.";
            return;
        }

        data.forEach(url => {
            const card = document.createElement("div");
            card.className = "url-card";

            const original = document.createElement("p");
            original.textContent = url.original_url;

            const shortLink = document.createElement("a");
            shortLink.href = `/${encodeURIComponent(url.short_code)}`;
            shortLink.textContent = `${window.location.origin}/${url.short_code}`;
            shortLink.target = "_blank";
            shortLink.rel = "noopener noreferrer";

            const details = document.createElement("p");
            details.textContent =
                `Clicks: ${url.clicks} | Created: ${
                    url.created_at
                        ? new Date(url.created_at).toLocaleString()
                        : "Unknown"
                }`;

            const actions = document.createElement("div");
            actions.className = "url-actions";

            const copyButton = document.createElement("button");
            copyButton.textContent = "Copy";

            copyButton.addEventListener("click", async () => {
                try {
                    await navigator.clipboard.writeText(shortLink.href);
                    copyButton.textContent = "Copied!";
                } catch {
                    copyButton.textContent = "Copy failed";
                }
            });

            const aliasButton = document.createElement("button");
            aliasButton.textContent = "Edit alias";

            aliasButton.addEventListener("click", () => {
                editAlias(url.id);
            });

            const analyticsButton = document.createElement("button");
            analyticsButton.textContent = "Analytics";

            analyticsButton.addEventListener("click", () => {
                $("analytics-code").value = url.short_code;
                navigateTo("analytics");
                loadIndividualAnalytics(url.id);
            });

            const deleteButton = document.createElement("button");
            deleteButton.textContent = "Delete";
            deleteButton.className = "danger-button";

            deleteButton.addEventListener("click", () => {
                deleteUrl(url.id);
            });

            actions.append(
                copyButton,
                aliasButton,
                analyticsButton,
                deleteButton
            );

            card.append(original, shortLink, details, actions);
            container.appendChild(card);
        });

    } catch (error) {
        container.textContent = error.message;
    }
}


// =============================
// Delete URL
// =============================

async function deleteUrl(urlId) {
    if (!confirm("Are you sure you want to delete this URL?")) {
        return;
    }

    try {
        const response = await apiRequest(
            `/api/users/my-urls/${urlId}`,
            { method: "DELETE" }
        );

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Unable to delete URL");
        }

        await loadMyUrls();
        await loadMyAnalytics();

    } catch (error) {
        alert(error.message);
    }
}


// =============================
// Edit custom alias
// =============================

async function editAlias(urlId) {
    const alias = prompt("Enter your new custom alias:");

    if (!alias || !alias.trim()) return;

    try {
        const response = await apiRequest(
            `/api/users/my-urls/${urlId}/alias`,
            {
                method: "PATCH",
                body: JSON.stringify({
                    custom_alias: alias.trim()
                })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to update alias");
        }

        alert("Alias updated successfully.");
        await loadMyUrls();

    } catch (error) {
        alert(error.message);
    }
}


// =============================
// User analytics
// =============================

async function loadMyAnalytics() {
    try {
        const response = await apiRequest("/api/users/analytics");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load analytics");
        }

        $("total-urls").textContent = data.total_urls;
        $("total-clicks").textContent = data.total_clicks;

    } catch (error) {
        console.error("Analytics error:", error);
    }
}


// =============================
// Individual URL analytics
// =============================

async function loadIndividualAnalytics(urlId) {
    const container = $("analytics-result");

    container.textContent = "Loading URL analytics...";

    try {
        const response = await apiRequest(
            `/api/users/my-urls/${urlId}/analytics`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load URL analytics");
        }

        container.replaceChildren();

        const fields = [
            ["Original URL", data.original_url],
            ["Short code", data.short_code],
            ["Clicks", data.clicks],
            ["Custom URL", data.is_custom ? "Yes" : "No"],
            ["Created", new Date(data.created_at).toLocaleString()],
            ["Expires", data.expires_at
                ? new Date(data.expires_at).toLocaleString()
                : "Never"],
            ["Expired", data.is_expired ? "Yes" : "No"]
        ];

        fields.forEach(([label, value]) => {
            const paragraph = document.createElement("p");
            paragraph.textContent = `${label}: ${value}`;
            container.appendChild(paragraph);
        });

    } catch (error) {
        container.textContent = error.message;
    }
}


// =============================
// Analytics search
// =============================

$("analytics-button").addEventListener("click", async () => {
    const code = $("analytics-code").value.trim();

    if (!code) {
        showMessage($("analytics-result"), "Enter a short code.", "error");
        return;
    }

    try {
        const response = await apiRequest(
            `/api/stats/${encodeURIComponent(code)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to find URL");
        }

        const container = $("analytics-result");
        container.replaceChildren();

        [
            ["Original URL", data.original_url],
            ["Short code", data.short_code],
            ["Clicks", data.clicks],
            ["Custom URL", data.is_custom ? "Yes" : "No"],
            ["Created", new Date(data.created_at).toLocaleString()]
        ].forEach(([label, value]) => {
            const paragraph = document.createElement("p");
            paragraph.textContent = `${label}: ${value}`;
            container.appendChild(paragraph);
        });

    } catch (error) {
        showMessage($("analytics-result"), error.message, "error");
    }
});

$("refresh-urls").addEventListener("click", loadMyUrls);


// Delete account
$("delete-account-button").addEventListener("click", async () => {
    const password = $("delete-password").value;

    if (!password) {
        alert("Please enter your current password.");
        return;
    }

    const confirmed = confirm(
        "Are you sure you want to delete your account? This action cannot be undone."
    );

    if (!confirmed) return;

    try {
        const query = new URLSearchParams({
            current_password: password
        });

        const response = await apiRequest(
            `/api/users/me?${query.toString()}`,
            {
                method: "DELETE"
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Account deletion failed.");
        }

        alert("Your account has been deleted successfully.");

        $("delete-password").value = "";

        await logoutUser();

    } catch (error) {
        alert(error.message);
    }
});
