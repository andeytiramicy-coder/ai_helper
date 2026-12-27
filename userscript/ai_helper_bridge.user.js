// ==UserScript==
// @name         AI Code Factory Bridge (Multi-Backend)
// @namespace    https://github.com
// @version      3.2.0
// @description  Autonomous browser bridge connecting Google AI Mode, Gemini, ChatGPT, and Qwen Chat to local AI Code Factory (port 8765).
// @author       andeytiramicy-coder
// @match        https://www.google.com/search*
// @match        https://gemini.google.com/*
// @match        https://aistudio.google.com/*
// @match        https://chatgpt.com/*
// @match        https://chat.qwen.ai/*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// @connect      localhost
// ==/UserScript==

(function () {
    'use strict';

    const SERVER_URLS = ['http://' + '127.0.0.1:8765/step', 'http://localhost:8765/step'];
    const WORKER_ID = `${location.hostname}_${Math.random().toString(36).slice(2, 7)}`;
    let isBusy = false;
    let lastSentAnswer = '';

    const ADAPTERS = {
        'www.google.com': {
            inputSelector: 'textarea[name="q"], textarea[aria-label], div[contenteditable="true"][role="textbox"], div.ql-editor[contenteditable="true"]',
            sendBtnSelector: 'button[aria-label*="Send"], button[aria-label*="?????????"], button[type="submit"], button.send-button',
            stopBtnSelector: 'button[aria-label*="Stop"], button[aria-label*="??????????"], mat-icon[data-mat-icon-name="stop"]',
            responseSelector: '[data-container-id] [data-attrid], model-response message-content, .model-response-text, div[data-md], .markdown'
        },
        'gemini.google.com': {
            inputSelector: 'div.ql-editor[contenteditable="true"], rich-textarea div[contenteditable="true"]',
            sendBtnSelector: 'button.send-button, button[aria-label*="Send"], button[aria-label*="?????????"]',
            stopBtnSelector: 'button[aria-label*="Stop"], mat-icon[data-mat-icon-name="stop"]',
            responseSelector: 'model-response message-content, .model-response-text'
        },
        'chatgpt.com': {
            inputSelector: '#prompt-textarea, div[contenteditable="true"][id="prompt-textarea"]',
            sendBtnSelector: 'button[data-testid="send-button"], button[aria-label*="Send"]',
            stopBtnSelector: 'button[data-testid="stop-button"]',
            responseSelector: 'div[data-message-author-role="assistant"] .markdown'
        },
        'chat.qwen.ai': {
            inputSelector: 'textarea#chat-input, textarea[placeholder]',
            sendBtnSelector: 'button#send-message-button, button[type="submit"]',
            stopBtnSelector: 'button[aria-label*="Stop"], .stop-button',
            responseSelector: '.message-content, .markdown-body'
        }
    };

    function getAdapter() {
        return ADAPTERS[location.hostname] || null;
    }

    function sendRequestOnce(url, body) {
        return new Promise((resolve, reject) => {
            GM_xmlhttpRequest({
                method: 'POST',
                url,
                headers: { 'Content-Type': 'application/json' },
                data: body,
                timeout: 5000,
                onload: (res) => {
                    if (res.status >= 200 && res.status < 300) {
                        try {
                            resolve(JSON.parse(res.responseText || '{}'));
                        } catch {
                            resolve({});
                        }
                    } else {
                        reject(new Error(`HTTP ${res.status}`));
                    }
                },
                onerror: () => reject(new Error('Network error')),
                ontimeout: () => reject(new Error('Request timeout'))
            });
        });
    }

    async function postStep(payload, retries = 4, delayMs = 1500) {
        const body = JSON.stringify({ worker_id: WORKER_ID, provider: location.hostname, ...payload });
        for (let attempt = 0; attempt <= retries; attempt++) {
            for (const url of SERVER_URLS) {
                try {
                    return await sendRequestOnce(url, body);
                } catch {
                    // try next host or retry with backoff
                }
            }
            if (attempt < retries) {
                await new Promise((r) => setTimeout(r, delayMs * (attempt + 1)));
            }
        }
        return {};
    }

    function setPromptText(el, text) {
        el.focus();
        if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set;
            if (nativeSetter) {
                nativeSetter.call(el, text);
            } else {
                el.value = text;
            }
            el.dispatchEvent(new Event('input', { bubbles: true }));
        } else {
            el.innerText = text;
            el.dispatchEvent(new InputEvent('input', { bubbles: true, data: text }));
        }
    }

    function getLatestResponseText(adapter) {
        const nodes = document.querySelectorAll(adapter.responseSelector);
        if (!nodes.length) return '';
        const last = nodes[nodes.length - 1];
        return (last.innerText || '').trim();
    }

    function isGenerating(adapter) {
        return Boolean(document.querySelector(adapter.stopBtnSelector));
    }

    async function waitForCompletion(adapter, prevText, timeoutMs = 180000) {
        return new Promise((resolve) => {
            let stableTicks = 0;
            let lastText = '';
            let lastMutationAt = Date.now();
            const startedAt = Date.now();

            const observer = new MutationObserver(() => {
                lastMutationAt = Date.now();
                stableTicks = 0;
            });

            observer.observe(document.body, { childList: true, subtree: true, characterData: true });

            const cleanup = (result) => {
                clearInterval(timer);
                observer.disconnect();
                resolve(result);
            };

            const hasCompleteProtocol = (txt) => {
                if (!txt || txt === prevText) return false;
                if (!/===\s*(?:NEXT\s*:[\(^\\)n=]+|DONE)\s*===/.test(txt)) return false;
                const fences = (txt.match(/```/g) || []).length;
                return fences === 0 || fences % 2 === 0;
            };

            const timer = setInterval(() => {
                const current = getLatestResponseText(adapter);
                const generating = isGenerating(adapter);

                if (hasCompleteProtocol(current) && (!generating || current === lastText)) {
                    cleanup(current);
                    return;
                }

                if (!generating && current && current !== prevText) {
                    if (current === lastText) {
                        stableTicks++;
                    } else {
                        stableTicks = 0;
                        lastText = current;
                    }
                    if (stableTicks >= 2 && (Date.now() - lastMutationAt >= 500 || stableTicks >= 3)) {
                        cleanup(current);
                        return;
                    }
                } else {
                    if (current !== lastText) {
                        stableTicks = 0;
                        lastText = current;
                    }
                }

                if (Date.now() - startedAt >= timeoutMs) {
                    cleanup(current && current !== prevText ? current : '');
                }
            }, 400);
        });
    }

    async function pollLoop() {
        const adapter = getAdapter();
        if (!adapter || isBusy) return;

        isBusy = true;
        try {
            let stepData = await postStep({ action: 'poll' });
            let prompt = ((stepData.action === 'reply' ? stepData.text : '') || stepData.prompt || stepData.text || '').trim();

            while (prompt) {
                const inputEl = document.querySelector(adapter.inputSelector);
                if (!inputEl) break;

                const prevText = getLatestResponseText(adapter);
                setPromptText(inputEl, prompt);

                await new Promise((r) => setTimeout(r, 300));
                const sendBtn = document.querySelector(adapter.sendBtnSelector);
                if (sendBtn && !sendBtn.disabled) {
                    sendBtn.click();
                } else {
                    inputEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }));
                }

                const answer = await waitForCompletion(adapter, prevText);
                if (!answer || answer === lastSentAnswer) break;

                const hasAddTasks = /===\s*ADD_TASKS\s*:[\s\S]*?===\s*END\s*===/i.test(answer);
                lastSentAnswer = answer;
                stepData = await postStep({
                    action: 'result',
                    answer,
                    command_type: hasAddTasks ? 'ADD_TASKS' : 'STANDARD',
                    cancel_heavy_task: hasAddTasks,
                });

                if (stepData && stepData.action === 'wait') {
                    prompt = '';
                } else {
                    prompt = ((stepData && stepData.action === 'reply' ? stepData.text : '') || (stepData && (stepData.prompt || stepData.text)) || '').trim();
                }
            }
        } catch (err) {
            console.warn('[AI Bridge] pollLoop error:', err);
        } finally {
            isBusy = false;
        }
    }

    console.log(`[AI Bridge] Active on ${location.hostname} (worker: ${WORKER_ID})`);
    setInterval(pollLoop, 1000);
})();