/**
 * Live-updates the "received" multiline widget on BBoxStudioPrompt nodes
 * whenever BBox Studio POSTs a new prompt — no queue needed to see the text.
 */
import { app } from "../../scripts/app.js";

const BRIDGE = "http://127.0.0.1:18981";
let lastVersion = -1;
let timer = null;

function findReceivedWidget(node) {
    if (!node || !node.widgets) return null;
    for (const w of node.widgets) {
        if (w && (w.name === "received" || w.name === "Received")) return w;
    }
    for (const w of node.widgets) {
        if (w && (w.type === "customtext" || w.type === "text" || w.type === "string")) {
            return w;
        }
    }
    return null;
}

function applyPromptToNodes(prompt) {
    const nodes = app.graph?._nodes || [];
    for (const node of nodes) {
        const type = node.comfyClass || node.type || node.constructor?.type;
        if (type !== "BBoxStudioPrompt") continue;
        const w = findReceivedWidget(node);
        if (!w) continue;
        try {
            w.value = prompt;
            if (typeof w.callback === "function") {
                try { w.callback(prompt); } catch (e) {}
            }
            node.setDirtyCanvas?.(true, true);
        } catch (e) {}
    }
    try { app.graph?.setDirtyCanvas?.(true, true); } catch (e) {}
}

async function poll() {
    try {
        const res = await fetch(BRIDGE + "/bbox/prompt", { method: "GET", cache: "no-store" });
        if (!res.ok) return;
        const data = await res.json();
        const ver = data.version | 0;
        const prompt = data.prompt || "";
        if (ver !== lastVersion) {
            lastVersion = ver;
            if (prompt) applyPromptToNodes(prompt);
        }
    } catch (e) {}
}

function start() {
    if (timer) return;
    timer = setInterval(poll, 500);
    poll();
}

app.registerExtension({
    name: "BBoxStudio.LivePrompt",
    async setup() {
        start();
    },
    async nodeCreated(node) {
        const type = node.comfyClass || node.type;
        if (type !== "BBoxStudioPrompt") return;
        try {
            const res = await fetch(BRIDGE + "/bbox/prompt", { cache: "no-store" });
            if (!res.ok) return;
            const data = await res.json();
            if (data.prompt) {
                lastVersion = data.version | 0;
                const w = findReceivedWidget(node);
                if (w) {
                    w.value = data.prompt;
                    node.setDirtyCanvas?.(true, true);
                }
            }
        } catch (e) {}
    },
});
