// ==UserScript==
// @name         AI Code Factory Bridge (Multi-Backend)
// @namespace    https://github.com
// @version      3.1.0
// @description  Autonomous browser bridge connecting Gemini, ChatGPT, and Qwen Chat to the local AI Code Factory server (port 8765).
// @author       andeytiramicy-coder
// @match        https://google.com*
// @match        https://chatgpt.com*
// @match        https://qwen.ai*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// @connect      localhost
// ==/UserScript==

(function () {
    'use strict';

    const SERVER_URLS = ['http://127.0.0', 'http://localhost:8765/step'];
    const WORKER_ID = `${location.hostname}_${Math.random().toString(36).slice(2, 7)}`;
    let isBusy = false;
    let lastSentAnswer = '';

    const ADAPTERS = {
        'https://google.com': {
            inputSelector: 'div.ql-editor[contenteditable="true"], rich-textarea div[contenteditable="true"]',
            sendBtnSelector: 'button.send-button, button[aria-label*="Send"], button[aria-label*="Отправить"]',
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

            const timer = setInterval(() => {
                const current = getLatestResponseText(adapter);
                const generating = isGenerating(adapter);
                const idleMs = Date.now() - lastMutationAt;

                if (!generating && current && current !== prevText && idleMs >= 1200) {
                    if (current === lastText) {
                        stableTicks++;
                    } else {
                        stableTicks = 0;
                        lastText = current;
                    }
                    if (stableTicks >= 3) {
                        cleanup(current);
                        return;
                    }
                } else if (generating) {
                    stableTicks = 0;
                    lastText = current;
                }

                if (Date.now() - startedAt >= timeoutMs) {
                    cleanup(current && current !== prevText ? current : '');
                }
            }, 800);
        });
    }

    async function pollLoop() {
        const adapter = getAdapter();
        if (!adapter || isBusy) return;

        isBusy = true;
        try {
            const stepData = await postStep({ action: 'poll' });
            const prompt = (stepData.prompt || '').trim();
            if (!prompt) {
                isBusy = false;
                return;
            }

            const inputEl = document.querySelector(adapter.inputSelector);
            if (!inputEl) {
                isBusy = false;
                return;
            }

            const prevText = getLatestResponseText(adapter);
            setPromptText(inputEl, prompt);

            await new Promise((r) => setTimeout(r, 400));
            const sendBtn = document.querySelector(adapter.sendBtnSelector);
            if (sendBtn && !sendBtn.disabled) {
                sendBtn.click();
            } else {
                inputEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }));
            }

            const answer = await waitForCompletion(adapter, prevText);
            if (answer && answer !== lastSentAnswer) {
                const hasAddTasks = /===\s*ADD_TASKS\s*:[\s\S]*?===\s*END\s*===/i.test(answer);
                lastSentAnswer = answer;
                const stepReply = await postStep({
                    action: 'result',
                    answer,
                    command_type: hasAddTasks ? 'ADD_TASKS' : 'STANDARD',
                    cancel_heavy_task: hasAddTasks,
                });
                if (hasAddTasks && stepReply && stepReply.text) {
                    console.log('[AI Bridge] ADD_TASKS detected: heavy task cancelled, sub-tasks queued.');
                }
            }
        } catch (err) {
            console.error('[AI Bridge] Error:', err);
        } finally {
            isBusy = false;
        }
    }

    console.log(`[AI Bridge] Active on ${location.hostname} (worker: ${WORKER_ID})`);
    setInterval(pollLoop, 2000);
})();