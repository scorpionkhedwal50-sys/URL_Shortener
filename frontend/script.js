
const form = document.getElementById("shorten-form");
const result = document.getElementById("result");
const shortUrlElement = document.getElementById("short-url");
const copyButton = document.getElementById("copy-button");
const message = document.getElementById("message");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const originalUrl = document.getElementById("original-url").value;
    const customAlias = document.getElementById("custom-alias").value.trim();

    const payload = {
        original_url: originalUrl
    };

    if (customAlias) {
        payload.custom_alias = customAlias;
    }

    message.textContent = "Generating short URL...";
    result.classList.add("hidden");

    try {
        const response = await fetch("/api/shorten", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to shorten URL");
        }

        shortUrlElement.href = data.short_url;
        shortUrlElement.textContent = data.short_url;

        result.classList.remove("hidden");
        message.textContent = "URL created successfully!";

    } catch (error) {
        message.textContent = error.message;
    }
});

copyButton.addEventListener("click", async () => {
    try {
        await navigator.clipboard.writeText(shortUrlElement.href);
        message.textContent = "Copied to clipboard!";
    } catch (error) {
        message.textContent = "Unable to copy URL.";
    }
});
