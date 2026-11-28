
"use strict";

const BASE = "/api/local";
const TOKEN_KEY = "harvey-local-token";
const $ = (id) => document.getElementById(id);

const state = {
    token: "",
    businesses: [],
    products: [],
    prospects: [],
    jobs: [],
    businessId: "",
    productId: "",
    prospectId: "",
    page: "overview",
    busy: false,
    polling: false,
    selectedJob: "",
};

// Authentication

function initializeToken() {
    const fragment = new URLSearchParams(
        window.location.hash.slice(1)
    );

    const incoming = fragment.get("token");

    if (incoming) {
        state.token = incoming;

        try {
            sessionStorage.setItem(TOKEN_KEY, incoming);
        } catch {}

        history.replaceState(
            null,
            "",
            location.pathname + location.search
        );
    } else {
        try {
            state.token = sessionStorage.getItem(TOKEN_KEY) || "";
        } catch {}
    }
}

async function api(path, method = "GET", body = undefined) {
    if (!state.token) {
        throw new Error(
            "Open the private dashboard URL printed in your terminal."
        );
    }

    const options = {
        method,
        headers: {
            Authorization: `Bearer ${state.token}`,
            Accept: "application/json",
        },
        cache: "no-store",
    };

    if (body !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }

    const response = await fetch(BASE + path, options);

    if (response.status === 401) {
        state.token = "";

        try {
            sessionStorage.removeItem(TOKEN_KEY);
        } catch {}

        setConnection(false);

        throw new Error(
            "Authorization expired. Reopen the private dashboard URL."
        );
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        const detail = data.detail;

        throw new Error(
            typeof detail === "string"
                ? detail
                : detail
                    ? JSON.stringify(detail)
                    : `HTTP ${response.status}`
        );
    }

    return data;
}

// UI helpers

function notify(message, type = "success") {
    const element = $("notification");
    element.textContent = message;
    element.className = type;
    element.hidden = false;
}

function setConnection(connected) {
    const element = $("connection-status");

    element.textContent = connected
        ? "Backend connected"
        : "Disconnected";

    element.className = connected
        ? "badge online"
        : "badge offline";
}

function formatValue(value) {
    if (value === null || value === undefined || value === "") {
        return "No results yet.";
    }

    if (Array.isArray(value)) {
        return value.length
            ? value.map(item => formatValue(item)).join("\n\n")
            : "No results yet.";
    }

    if (typeof value === "object") {
        const entries = Object.entries(value);

        if (!entries.length) {
            return "No results yet.";
        }

        return entries.map(([key, item]) => {
            const title = key
                .replaceAll("_", " ")
                .replace(/^./, c => c.toUpperCase());

            return `${title}:\n${formatValue(item)}`;
        }).join("\n\n");
    }

    return String(value);
}

function showValue(id, value) {
    $(id).textContent = formatValue(value);
}

function listFrom(data, key) {
    if (Array.isArray(data)) return data;
    if (Array.isArray(data?.[key])) return data[key];
    if (Array.isArray(data?.items)) return data.items;

    throw new Error(`Unexpected ${key} response format.`);
}

function formData(form) {
    return Object.fromEntries(new FormData(form).entries());
}

function makeElement(tag, text = "", className = "") {
    const element = document.createElement(tag);

    if (text !== "") {
        element.textContent = String(text);
    }

    if (className) {
        element.className = className;
    }

    return element;
}

function makeButton(text, callback, className = "secondary small") {
    const button = makeElement("button", text, className);

    button.type = "button";
    button.addEventListener("click", () => perform(callback));

    return button;
}

function emptyState(container, message) {
    container.replaceChildren(
        makeElement("div", message, "empty-state")
    );
}

function selectedBusiness() {
    return state.businesses.find(
        item => item.id === state.businessId
    );
}

function selectedProduct() {
    return state.products.find(
        item => item.id === state.productId
    );
}

function selectedProspect() {
    return state.prospects.find(
        item => item.id === state.prospectId
    );
}

function requireBusiness() {
    if (!state.businessId) {
        throw new Error("Select or create a business first.");
    }

    return state.businessId;
}

function requireProduct() {
    if (!state.productId) {
        throw new Error("Select or create a product first.");
    }

    return state.productId;
}

function requireProspect() {
    if (!state.prospectId) {
        throw new Error("Select or create a prospect first.");
    }

    return state.prospectId;
}

function prospectPath() {
    return `/products/${requireProduct()}/prospects/${requireProspect()}`;
}

async function perform(action) {
    if (state.busy) return;

    state.busy = true;

    try {
        await action();
    } catch (error) {
        notify(error.message, "error");
    } finally {
        state.busy = false;
    }
}

// Navigation

function navigate(page) {
    state.page = page;

    document.querySelectorAll(".page").forEach(element => {
        element.classList.toggle(
            "active",
            element.id === `page-${page}`
        );
    });

    document.querySelectorAll(".nav-item").forEach(button => {
        const active = button.dataset.page === page;

        button.classList.toggle("active", active);

        if (active) {
            $("page-title").textContent = button.textContent;
        }
    });
}

// Workspace selection

function populateSelect(id, records, selected, label, placeholder) {
    const select = $(id);

    select.replaceChildren(
        new Option(placeholder, "")
    );

    for (const record of records) {
        select.appendChild(
            new Option(label(record), record.id)
        );
    }

    select.value = selected || "";
}

function preserveSelection(records, current) {
    if (records.some(item => item.id === current)) {
        return current;
    }

    return records[0]?.id || "";
}

function renderSelectors() {
    populateSelect(
        "business-select",
        state.businesses,
        state.businessId,
        item => item.name,
        "Select business"
    );

    populateSelect(
        "product-select",
        state.products,
        state.productId,
        item => item.name,
        "Select product"
    );

    populateSelect(
        "prospect-select",
        state.prospects,
        state.prospectId,
        item => item.company_name,
        "Select prospect"
    );

    updateTaskButtons();
}

async function loadWorkspace() {
    state.businesses = listFrom(
        await api("/businesses"),
        "businesses"
    );

    state.businessId = preserveSelection(
        state.businesses,
        state.businessId
    );

    state.products = state.businessId
        ? listFrom(
            await api(`/businesses/${state.businessId}/products`),
            "products"
        )
        : [];

    state.productId = preserveSelection(
        state.products,
        state.productId
    );

    state.prospects = state.productId
        ? listFrom(
            await api(`/products/${state.productId}/prospects`),
            "prospects"
        )
        : [];

    state.prospectId = preserveSelection(
        state.prospects,
        state.prospectId
    );

    renderSelectors();
    renderRecords();
    renderStatistics();

    await loadResults();
}

async function chooseBusiness(id) {
    state.businessId = id;
    state.productId = "";
    state.prospectId = "";

    await loadWorkspace();
}

async function chooseProduct(id) {
    state.productId = id;
    state.prospectId = "";

    await loadWorkspace();
}

async function chooseProspect(id) {
    state.prospectId = id;

    renderSelectors();
    renderRecords();

    await loadResults();
}

// Business, product and prospect records

function renderRecordList(
    containerId,
    records,
    selectedId,
    title,
    description,
    selectAction,
    deleteAction
) {
    const container = $(containerId);
    container.replaceChildren();

    if (!records.length) {
        emptyState(container, "No records available.");
        return;
    }

    for (const record of records) {
        const card = makeElement(
            "article",
            "",
            record.id === selectedId
                ? "record selected"
                : "record"
        );

        card.appendChild(
            makeElement("h4", title(record))
        );

        card.appendChild(
            makeElement("p", description(record))
        );

        const actions = makeElement(
            "div", "", "record-actions"
        );

        actions.appendChild(
            makeButton(
                record.id === selectedId ? "Selected" : "Select",
                () => selectAction(record.id)
            )
        );

        actions.appendChild(
            makeButton(
                "Delete",
                () => deleteAction(record),
                "danger small"
            )
        );

        card.appendChild(actions);
        container.appendChild(card);
    }
}

function renderRecords() {
    renderRecordList(
        "business-list",
        state.businesses,
        state.businessId,
        item => item.name,
        item => item.industry || item.description || "Business",
        chooseBusiness,
        async item => {
            if (!confirm(
                `Delete ${item.name} and its related records?`
            )) return;

            await api(`/businesses/${item.id}`, "DELETE");
            await loadWorkspace();
            notify("Business deleted.");
        }
    );

    renderRecordList(
        "product-list",
        state.products,
        state.productId,
        item => item.name,
        item => item.description,
        chooseProduct,
        async item => {
            if (!confirm(
                `Delete ${item.name} and its related prospects?`
            )) return;

            await api(
                `/businesses/${state.businessId}/products/${item.id}`,
                "DELETE"
            );

            await loadWorkspace();
            notify("Product deleted.");
        }
    );

    renderRecordList(
        "prospect-list",
        state.prospects,
        state.prospectId,
        item => item.company_name,
        item => `Score: ${item.score ?? 0}/100 | ${item.status || "new"}`,
        chooseProspect,
        async item => {
            if (!confirm(`Delete ${item.company_name}?`)) return;

            await api(
                `/products/${state.productId}/prospects/${item.id}`,
                "DELETE"
            );

            await loadWorkspace();
            notify("Prospect deleted.");
        }
    );
}

function renderStatistics() {
    $("stat-businesses").textContent = state.businesses.length;
    $("stat-products").textContent = state.products.length;
    $("stat-prospects").textContent = state.prospects.length;
}

// Display persisted AI results

async function loadResults() {
    const business = selectedBusiness();
    const prospect = selectedProspect();

    showValue("business-profile", business?.profile);

    showValue("product-icp", null);

    if (state.productId) {
        const data = await api(
            `/products/${state.productId}/icp`
        );

        showValue(
            "product-icp",
            data.icp?.profile ?? data.icp
        );
    }

    showValue("result-research", prospect?.research);
    showValue("result-signals", prospect?.signals);
    showValue("result-problem", prospect?.problem_statement);

    showValue(
        "result-score",
        prospect
            ? {
                score: `${prospect.score ?? 0}/100`,
                reasoning: prospect.score_reason || "Not scored yet.",
            }
            : null
    );

    $("outreach-subject").value =
        prospect?.outreach?.subject || "";

    $("outreach-body").value =
        prospect?.outreach?.body || "";

    showValue(
        "outreach-reason",
        prospect?.outreach?.personalization_reason
    );

    showValue(
        "reply-result",
        prospect?.reply_classification
    );

    showValue("search-results", "No search performed.");

    if (state.productId && state.prospectId) {
        await loadEvidenceStatus();
    } else {
        showValue("evidence-status", "Select a prospect.");
    }
}

async function loadEvidenceStatus() {
    const result = await api(
        prospectPath() + "/evidence/status"
    );

    showValue("evidence-status", result);
}


function isTaskActive(task) {
    return state.jobs.some(job => {
        if (job.task !== task) {
            return false;
        }

        if (!["queued", "running"].includes(job.status)) {
            return false;
        }

        if (task === "business_profile") {
            return job.business_id === state.businessId;
        }

        if (task === "product_icp") {
            return job.product_id === state.productId;
        }

        return (
            job.product_id === state.productId &&
            job.prospect_id === state.prospectId
        );
    });
}

function updateTaskButtons() {
    document.querySelectorAll("[data-task]").forEach(button => {
        const task = button.dataset.task;

        if (!button.dataset.originalLabel) {
            button.dataset.originalLabel = button.textContent.trim();
        }

        const active = isTaskActive(task);

        button.disabled = active;
        button.textContent = active
            ? "Queued / Running..."
            : button.dataset.originalLabel;

        button.title = active
            ? "This AI task is already in progress."
            : "";
    });

    const replyButton = document.querySelector(
        '#reply-form button[type="submit"]'
    );

    if (replyButton) {
        replyButton.disabled = isTaskActive("reply_classification");
    }
}


// AI job submission

async function submitJob(task, replyText = "") {
    if (isTaskActive(task)) {
        throw new Error(
            "This AI task is already queued or running. Please wait."
        );
    }

    const payload = {
        task,
        model: "qwen3:4b",
    };

    if (task === "business_profile") {
        payload.business_id = requireBusiness();
    } else {
        payload.product_id = requireProduct();

        if (task !== "product_icp") {
            payload.prospect_id = requireProspect();
        }
    }

    if (task === "reply_classification") {
        if (!replyText.trim()) {
            throw new Error("Enter a sample reply.");
        }

        payload.reply_text = replyText;
    }

    const job = await api("/jobs", "POST", payload);
    state.jobs.unshift(job);
    updateTaskButtons();

    notify(
        `${task.replaceAll("_", " ")} submitted to the local AI queue.`
    );

    state.selectedJob = job.id || "";

    await loadJobs();
}

// Job monitoring

function statusBadge(status) {
    const allowed = [
        "queued", "running", "completed", "failed"
    ];

    return makeElement(
        "span",
        status,
        "badge " + (
            allowed.includes(status) ? status : ""
        )
    );
}

async function inspectJob(id) {
    state.selectedJob = id;

    const job = await api(`/jobs/${id}`);

    showValue("job-details", job);
    navigate("jobs");
}

function renderJobs() {
    const table = $("jobs-table");
    const overview = $("overview-jobs");
    const filter = $("job-filter").value;

    table.replaceChildren();
    overview.replaceChildren();

    const jobs = filter
        ? state.jobs.filter(job => job.status === filter)
        : state.jobs;

    if (!jobs.length) {
        const row = makeElement("tr");
        const cell = makeElement("td", "No matching jobs.");

        cell.colSpan = 5;
        row.appendChild(cell);
        table.appendChild(row);
    }

    for (const job of jobs) {
        const row = makeElement("tr");

        row.appendChild(
            makeElement("td", job.task.replaceAll("_", " "))
        );

        const status = makeElement("td");
        status.appendChild(statusBadge(job.status));
        row.appendChild(status);

        row.appendChild(
            makeElement("td", job.model || "qwen3:4b")
        );

        row.appendChild(
            makeElement("td", job.attempts ?? 0)
        );

        const actions = makeElement("td");

        actions.appendChild(
            makeButton("Details", () => inspectJob(job.id))
        );

        if (job.status === "failed") {
            actions.appendChild(
                makeButton("Retry", async () => {
                    await api(`/jobs/${job.id}/retry`, "POST");
                    await loadJobs();
                    notify("Job queued for retry.");
                })
            );
        }

        row.appendChild(actions);
        table.appendChild(row);
    }

    if (!state.jobs.length) {
        emptyState(overview, "No jobs submitted yet.");
    }

    for (const job of state.jobs.slice(0, 5)) {
        const card = makeElement("div", "", "record");

        card.appendChild(
            makeElement("h4", job.task.replaceAll("_", " "))
        );

        card.appendChild(statusBadge(job.status));

        card.appendChild(
            makeElement("p", `Model: ${job.model || "qwen3:4b"}`)
        );

        card.appendChild(
            makeButton("View job", () => inspectJob(job.id))
        );

        overview.appendChild(card);
    }
}

async function loadJobs() {
    const previous = new Map(
        state.jobs.map(job => [job.id, job.status])
    );

    state.jobs = listFrom(
        await api("/jobs?limit=100"),
        "jobs"
    );

    renderJobs();
    updateTaskButtons();

    const completed = state.jobs.some(job =>
        job.status === "completed" &&
        previous.has(job.id) &&
        previous.get(job.id) !== "completed"
    );

    if (completed) {
        await loadWorkspace();
        notify("An AI job completed. Results refreshed.");
    }

    if (state.selectedJob) {
        const job = state.jobs.find(
            item => item.id === state.selectedJob
        );

        if (job) {
            showValue("job-details", job);
        }
    }
}

async function loadWorker() {
    const worker = await api("/worker/status");

    showValue("overview-worker", worker);
    showValue("system-worker", worker);

    setConnection(true);
}

async function refreshAll() {
    await loadWorkspace();
    await loadJobs();
    await loadWorker();
}

// Form handlers

function bindForm(id, handler) {
    $(id).addEventListener("submit", event => {
        event.preventDefault();

        const form = event.currentTarget;

        perform(() => handler(form, formData(form)));
    });
}

function bindForms() {
    bindForm("business-form", async (form, data) => {
        const business = await api(
            "/businesses", "POST", data
        );

        state.businessId = business.id;
        state.productId = "";
        state.prospectId = "";

        form.reset();
        await loadWorkspace();
        notify("Business created successfully.");
    });

    bindForm("product-form", async (form, data) => {
        data.benefits = data.benefits
            .split("\n")
            .map(item => item.trim())
            .filter(Boolean);

        const product = await api(
            `/businesses/${requireBusiness()}/products`,
            "POST",
            data
        );

        state.productId = product.id;
        state.prospectId = "";

        form.reset();
        await loadWorkspace();
        notify("Product created successfully.");
    });

    bindForm("prospect-form", async (form, data) => {
        const prospect = await api(
            `/products/${requireProduct()}/prospects`,
            "POST",
            data
        );

        state.prospectId = prospect.id;

        form.reset();
        await loadWorkspace();
        notify("Prospect added successfully.");
    });

    bindForm("research-form", async (form, data) => {
        notify("Collecting public website evidence...");

        await api(
            prospectPath() + "/research",
            "POST",
            data
        );

        await loadWorkspace();
        notify("Public evidence collected and indexed.");
    });

    bindForm("evidence-form", async (form, data) => {
        notify("Indexing evidence using local embeddings...");

        await api(
            prospectPath() + "/evidence",
            "POST",
            data
        );

        form.reset();
        await loadWorkspace();
        notify("Evidence imported and indexed locally.");
    });

    bindForm("search-form", async (form, data) => {
        const result = await api(
            prospectPath() + "/evidence/search",
            "POST",
            {
                query: data.query,
                top_k: 3,
            }
        );

        showValue("search-results", result.results);
        notify("Local semantic search completed.");
    });

    bindForm("reply-form", async (form, data) => {
        await submitJob(
            "reply_classification",
            data.reply_text
        );
    });
}

// Event listeners

function bindEvents() {
    document.querySelectorAll(".nav-item").forEach(button => {
        button.addEventListener("click", () => {
            navigate(button.dataset.page);
        });
    });

    document.querySelectorAll("[data-task]").forEach(button => {
        button.addEventListener("click", () => {
            perform(() => submitJob(button.dataset.task));
        });
    });

    $("business-select").addEventListener("change", event => {
        const id = event.target.value;
        perform(() => chooseBusiness(id));
    });

    $("product-select").addEventListener("change", event => {
        const id = event.target.value;
        perform(() => chooseProduct(id));
    });

    $("prospect-select").addEventListener("change", event => {
        const id = event.target.value;
        perform(() => chooseProspect(id));
    });

    $("refresh-button").addEventListener("click", () => {
        perform(async () => {
            await refreshAll();
            notify("Dashboard refreshed.");
        });
    });

    $("job-filter").addEventListener("change", renderJobs);

    $("hardware-refresh").addEventListener("click", () => {
        perform(async () => {
            showValue("hardware-report", "Detecting hardware...");

            const report = await api("/hardware");

            showValue("hardware-report", report);
            notify("Hardware detection completed.");
        });
    });

    $("copy-email").addEventListener("click", () => {
        perform(async () => {
            const subject = $("outreach-subject").value;
            const body = $("outreach-body").value;

            if (!body.trim()) {
                throw new Error("Generate an email draft first.");
            }

            await navigator.clipboard.writeText(
                `Subject: ${subject}\n\n${body}`
            );

            notify("Email draft copied.");
        });
    });

    bindForms();
}

// Background polling

async function poll() {
    if (state.busy || state.polling || !state.token) {
        return;
    }

    state.polling = true;
    state.busy = true;

    try {
        await loadJobs();
        await loadWorker();
    } catch (error) {
        setConnection(false);
        notify(error.message, "error");
    } finally {
        state.polling = false;
        state.busy = false;
    }
}

// Application startup

async function initialize() {
    initializeToken();
    bindEvents();

    if (!state.token) {
        setConnection(false);

        notify(
            "Open the private dashboard URL printed in your terminal.",
            "error"
        );

        return;
    }

    state.busy = true;

    try {
        await refreshAll();
        notify("Local sales workspace ready.");
    } catch (error) {
        setConnection(false);
        notify(error.message, "error");
    } finally {
        state.busy = false;
    }

    window.setInterval(poll, 3000);
}

document.addEventListener("DOMContentLoaded", initialize);
