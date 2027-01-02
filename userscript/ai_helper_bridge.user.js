// ==UserScript==
// @name         AI Bridge (Чистый транспорт)
// @namespace    http://tampermonkey.net
// @version      5.0
// @description  Принимает задачу с localhost:8765, отправляет в чат, копирует блок ответа и возвращает обратно
// @match        https://google.com*
// @match        https://google.com*
// @match        https://chatgpt.com*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// @connect      localhost
// ==/UserScript==

(function () {
    'use strict';

    const SERVER_URL = 'http://127.0.0';
    let isBusy = false;
    let sentCount = 0;
    let lastCopiedText = '';

    try {
        const origWrite = navigator.clipboard && navigator.clipboard.writeText
            ? navigator.clipboard.writeText.bind(navigator.clipboard)
            : null;
        if (origWrite) {
            navigator.clipboard.writeText = async (data) => {
                lastCopiedText = String(data || '');
                return origWrite(data);
            };
        }
    } catch (e) {}

    document.addEventListener('copy', () => {
        try {
            const sel = window.getSelection ? String(window.getSelection()) : '';
            if (sel) lastCopiedText = sel;
        } catch (e) {}
    }, true);

    function queryAllDeep(root, selector, out = []) {
        try {
            out.push(...root.querySelectorAll(selector));
            for (const el of root.querySelectorAll('*')) {
                if (el.shadowRoot) queryAllDeep(el.shadowRoot, selector, out);
            }
        } catch (e) {}
        return out;
    }

    function findBestInput() {
        const inputs = queryAllDeep(document, 'textarea, div[contenteditable="true"], [role="textbox"]').filter(el => {
            if (el.getAttribute('name') === 'q') return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return r.width > 80 && r.height > 15 && s.visibility !== 'hidden' && s.display !== 'none';
        });
        if (!inputs.length) return null;
        for (const el of inputs) {
            const h = ((el.getAttribute('placeholder') || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
            if (h.includes('задайте') || h.includes('спросите') || h.includes('введите') || h.includes('ask') || h.includes('message')) {
                return el;
            }
        }
        return inputs[inputs.length - 1];
    }

    function setPromptText(el, text) {
        el.focus();
        if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
            el.value = text;
            el.dispatchEvent(new Event('input', { bubbles: true }));
        } else {
            el.innerText = text;
            el.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
        }
    }

    function clickSendOrEnter(inputEl) {
        let parent = inputEl.parentElement;
        for (let i = 0; i < 6 && parent; i++) {
            const btns = Array.from(parent.querySelectorAll('button')).filter(b => {
                const r = b.getBoundingClientRect();
                const lbl = (b.getAttribute('aria-label') || '').toLowerCase();
                return r.width > 15 && r.height > 15 && !b.disabled && !lbl.includes('закрыть') && !lbl.includes('удалить') && !lbl.includes('add');
            });
            if (btns.length) {
                btns[btns.length - 1].click();
                return;
            }
            parent = parent.parentElement;
        }
        const opts = { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true };
        inputEl.dispatchEvent(new KeyboardEvent('keydown', opts));
        inputEl.dispatchEvent(new KeyboardEvent('keyup', opts));
    }

    function clickNewChatButton() {
        const candidates = queryAllDeep(document, 'button, a, [role="button"]').filter(el => {
            const r = el.getBoundingClientRect();
            if (r.width < 12 || r.height < 12) return false;
            const s = window.getComputedStyle(el);
            if (s.visibility === 'hidden' || s.display === 'none') return false;
            const meta = (
                (el.getAttribute('aria-label') || '') + ' ' +
                (el.getAttribute('title') || '') + ' ' +
                (el.getAttribute('data-testid') || '') + ' ' +
                (el.innerText || '')
            ).toLowerCase();
            return (
                meta.includes('новый чат') ||
                meta.includes('начать новый чат') ||
                meta.includes('new chat') ||
                meta.includes('create-new-chat') ||
                meta.includes('new-chat')
            );
        });
        if (!candidates.length) return false;
        candidates[0].click();
        return true;
    }

    function isGenerating() {
        const btns = queryAllDeep(document, 'button, [role="button"]');
        return btns.some(b => {
            const r = b.getBoundingClientRect();
            if (r.width < 12 || r.height < 12) return false;
            const lbl = ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).toLowerCase();
            return lbl.includes('остановить') || lbl.includes('stop generating') || lbl === 'stop';
        });
    }

    function getLastPreText() {
        const pres = queryAllDeep(document, 'pre');
        if (!pres.length) return '';
        const lastPre = pres[pres.length - 1];
        const codeEl = lastPre.querySelector('code');
        return ((codeEl ? codeEl.innerText : lastPre.innerText) || '').trim();
    }

    async function copyLastCodeBlock() {
        const bt = String.fromCharCode(96, 96, 96);
        const copyBtns = queryAllDeep(document, 'button, [role="button"]').filter(b => {
            const r = b.getBoundingClientRect();
            if (r.width < 12 || r.height < 12) return false;
            const lbl = ((b.getAttribute('aria-label') || '') + ' ' + (b.getAttribute('title') || '') + ' ' + (b.innerText || '')).toLowerCase();
            return lbl.includes('копировать') || lbl.includes('copy');
        });
        if (copyBtns.length) {
            lastCopiedText = '';
            copyBtns[copyBtns.length - 1].click();
            await new Promise(r => setTimeout(r, 300));
            if (!lastCopiedText && navigator.clipboard && navigator.clipboard.readText) {
                try { lastCopiedText = await navigator.clipboard.readText(); } catch (e) {}
            }
            if (lastCopiedText && lastCopiedText.trim()) {
                const clean = lastCopiedText.trim();
                return clean.startsWith(bt) ? clean : (bt + 'python\n' + clean + '\n' + bt);
            }
        }
        const raw = getLastPreText();
        if (raw && !/^(python|py|json|bash|sh|text)$/i.test(raw)) {
            return bt + 'python\n' + raw + '\n' + bt;
        }
        return '';
    }

    function waitForAnswer(prevPreText, timeoutMs = 180000) {
        return new Promise((resolve) => {
            let stableTicks = 0;
            let lastText = '';
            const startedAt = Date.now();
            const timer = setInterval(async () => {
                const current = getLastPreText();
                const generating = isGenerating();
                if (current && current !== prevPreText) {
                    if (current === lastText) stableTicks++;
                    else { lastText = current; stableTicks = 0; }
                    if (!generating && stableTicks >= 2) {
                        clearInterval(timer);
                        const copied = await copyLastCodeBlock();
                        resolve(copied || current);
                        return;
                    }
                }
                if (Date.now() - startedAt >= timeoutMs) {
                    clearInterval(timer);
                    const copied = await copyLastCodeBlock();
                    resolve(copied || (current !== prevPreText ? current : ''));
                }
            }, 500);
        });
    }

    function postStep(payload) {
        return new Promise((resolve) => {
            GM_xmlhttpRequest({
                method: 'POST',
                url: SERVER_URL,
                headers: { 'Content-Type': 'application/json' },
                data: JSON.stringify(payload),
                onload: (res) => {
                    try { resolve(JSON.parse(res.responseText)); }
                    catch (e) { resolve(null); }
                },
                onerror: () => resolve(null),
                ontimeout: () => resolve(null)
            });
        });
    }

    const hud = document.createElement('div');
    Object.assign(hud.style, {
        position: 'fixed', top: '16px', left: '100px', zIndex: '2147483647',
        background: 'rgba(15, 23, 42, 0.94)', color: '#e2e8f0', border: '1px solid #334155',
        borderRadius: '10px', padding: '10px 14px', fontFamily: 'Consolas, monospace', fontSize: '12px', maxWidth: '360px'
    });
    hud.innerHTML = '<div>🔌 <b>AI Bridge v5.0</b> <span id="ai-bridge-link">⏳</span></div><div id="ai-bridge-state" style="margin-top:4px;color:#38bdf8;">⏳ Запуск...</div>';
    (document.body || document.documentElement).appendChild(hud);

    const setHud = (t, c) => { const el = document.getElementById('ai-bridge-state'); if (el) { el.textContent = t; el.style.color = c || '#38bdf8'; } };
    const setLink = (ok) => { const el = document.getElementById('ai-bridge-link'); if (el) { el.textContent = ok ? ('🟢 8765 ОК (' + sentCount + ')') : '🔴 8765 нет связи'; el.style.color = ok ? '#4ade80' : '#f87171'; } };

    async function pollLoop() {
        if (isBusy) return;
        isBusy = true;
        try {
            let stepData = await postStep({ action: 'poll' });
            if (!stepData) { setLink(false); setHud('❌ Сервер 8765 не отвечает', '#f87171'); return; }
            setLink(true);
            if (stepData.action === 'wait') { setHud('🟢 Связь есть, жду задачу...', '#4ade80'); return; }
            let prompt = String(stepData.text || stepData.prompt || '').trim();
            while (prompt) {
                const inputEl = findBestInput();
                if (!inputEl) { setHud('❌ Поле ввода не найдено', '#f87171'); break; }
                const prevPre = getLastPreText();
                setHud('📤 Отправляю задачу в чат...', '#38bdf8');
                setPromptText(inputEl, prompt);
                await new Promise(r => setTimeout(r, 400));
                const genStartMs = Date.now();
                clickSendOrEnter(inputEl);
                setHud('⏳ Жду ответ от ИИ...', '#fbbf24');
                const answer = await waitForAnswer(prevPre);
                const genDurationMs = Math.max(0, Date.now() - genStartMs);
                if (!answer) {
                    setHud('⚠️ Пустой ответ / таймаут ИИ — шлю пинок...', '#fbbf24');
                    const nudgeData = await postStep({ action: 'timeout', status: 'timeout', answer: '', gen_duration_ms: genDurationMs });
                    if (nudgeData && (nudgeData.text || nudgeData.prompt)) {
                        prompt = String(nudgeData.text || nudgeData.prompt || '').trim();
                        continue;
                    }
                    break;
                }
                setHud('📥 Копирую и отправляю в систему...', '#38bdf8');
                const hasAddTasks = /===\s*ADD_TASKS\s*:[\s\S]*?===\s*END\s*===/i.test(answer);
                stepData = await postStep({
                    action: 'result',
                    answer,
                    gen_duration_ms: genDurationMs,
                    command_type: hasAddTasks ? 'ADD_TASKS' : 'STANDARD',
                    cancel_heavy_task: hasAddTasks
                });
                if (!stepData) { setLink(false); break; }
                sentCount++;
                setLink(true);
                if (stepData.action === 'wait') { prompt = ''; setHud('✅ Готово! Жду следующую...', '#4ade80'); }
                else { prompt = String(stepData.text || stepData.prompt || '').trim(); }
            }
        } catch (e) {
            setHud('⚠️ Ошибка: ' + e.message, '#f87171');
        } finally {
            isBusy = false;
        }
    }

    setInterval(pollLoop, 1200);
})();
