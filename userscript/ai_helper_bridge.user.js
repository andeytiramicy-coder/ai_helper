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

    const SERVER_URL = 'http://127.0.0';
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

    function postStep(payload) {
        return new Promise((resolve) => {
            GM_xmlhttpRequest({
                method: 'POST',
                url: SERVER_URL,
                headers: { 'Content-Type': 'application/json' },
                data: JSON.stringify({ worker_id: WORKER_ID, provider: location.hostname, ...payload }),
                onload: (res) => {
                    try {
                        resolve(JSON.parse(res.responseText || '{}'));
                    } catch {
                        resolve({});
                    }
                },
                onerror: () => resolve({})
            });
        });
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

    async function waitForCompletion(adapter, prevText) {
        return new Promise((resolve) => {
            let stableTicks = 0;
            let lastText = '';

            const observer = new MutationObserver(() => {
                if (!isGenerating(adapter)) {
                    const current = getLatestResponseText(adapter);
                    if (current && current !== prevText) {
                        stableTicks++;
                    }
                }
            });

            observer.observe(document.body, { childList: true, subtree: true, characterData: true });

            const timer = setInterval(() => {
                const current = getLatestResponseText(adapter);
                if (!isGenerating(adapter) && current && current !== prevText) {
                    if (current === lastText) {
                        stableTicks++;
                    } else {
                        stableTicks = 0;
                        lastText = current;
                    }
                    if (stableTicks >= 2) {
                        clearInterval(timer);
                        observer.disconnect();
                        resolve(current);
                    }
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
                lastSentAnswer = answer;
                await postStep({ action: 'result', answer });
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