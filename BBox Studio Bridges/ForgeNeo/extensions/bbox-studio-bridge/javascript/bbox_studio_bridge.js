/**
 * BBox Studio bridge (Forge Neo / A1111)
 * Polls the local bridge server and writes received prompts into txt2img.
 * No UI — silent companion to scripts/bbox_studio_bridge.py
 */
(function () {
    const BRIDGE = "http://127.0.0.1:18982";
    let lastVersion = -1;
    let timer = null;

    function gradioApp() {
        const app = document.querySelector("gradio-app");
        return app && app.shadowRoot ? app.shadowRoot : document;
    }

    function findTxt2ImgPrompt() {
        const root = gradioApp();
        // Common A1111 / Forge ids and fallbacks
        const selectors = [
            "#txt2img_prompt textarea",
            "#txt2img_prompt input",
            "textarea#txt2img_prompt",
            "#txt2img_prompt > label > textarea",
            "#txt2img_prompt > div > div > textarea",
        ];
        for (const sel of selectors) {
            const el = root.querySelector(sel);
            if (el) return el;
        }
        // Broader fallback: first large textarea on txt2img tab
        const tab = root.querySelector("#tab_txt2img") || root;
        const areas = tab.querySelectorAll("textarea");
        if (areas && areas.length) return areas[0];
        return null;
    }

    function setPrompt(text) {
        const el = findTxt2ImgPrompt();
        if (!el) return false;
        el.value = text;
        el.dispatchEvent(new Event("input", { bubbles: true }));
        el.dispatchEvent(new Event("change", { bubbles: true }));
        // Gradio sometimes needs a native value setter
        try {
            const proto = window.HTMLTextAreaElement
                ? window.HTMLTextAreaElement.prototype
                : null;
            const desc = proto && Object.getOwnPropertyDescriptor(proto, "value");
            if (desc && desc.set) {
                desc.set.call(el, text);
                el.dispatchEvent(new Event("input", { bubbles: true }));
            }
        } catch (e) {}
        return true;
    }

    async function poll() {
        try {
            const res = await fetch(BRIDGE + "/bbox/prompt", {
                method: "GET",
                cache: "no-store",
            });
            if (!res.ok) return;
            const data = await res.json();
            const ver = data.version | 0;
            const prompt = data.prompt || "";
            if (ver !== lastVersion && prompt) {
                lastVersion = ver;
                setPrompt(prompt);
            }
        } catch (e) {
            // Bridge offline — silent
        }
    }

    function start() {
        if (timer) return;
        timer = setInterval(poll, 600);
        poll();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
    // Forge may load UI late
    setTimeout(start, 2000);
    setTimeout(start, 5000);
})();
