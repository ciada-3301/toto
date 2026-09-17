/**
 * Toto-English Translation Client Script
 */

document.addEventListener('DOMContentLoaded', () => {
    // Elements
    const sourceInput = document.getElementById('source-input');
    const targetOutput = document.getElementById('target-output');
    const targetScriptOutput = document.getElementById('target-script-output');
    const charCount = document.getElementById('char-count');
    const translateBtn = document.getElementById('translate-btn');
    const clearBtn = document.getElementById('clear-btn');
    const copyBtn = document.getElementById('copy-btn');
    const swapBtn = document.getElementById('swap-btn');
    const sourceLangLabel = document.getElementById('source-lang-label');
    const targetLangLabel = document.getElementById('target-lang-label');
    const methodBadge = document.getElementById('method-badge');
    const sourceTag = document.getElementById('source-tag');
    const pillGroup = document.getElementById('pill-group');
    const lexiconSearch = document.getElementById('lexicon-search');
    const lexiconTbody = document.getElementById('lexicon-tbody');

    let currentDirection = 'en2toto';
    let debounceTimer = null;
    let allLexiconData = [];

    // Direction swap
    swapBtn.addEventListener('click', () => {
        if (currentDirection === 'en2toto') {
            currentDirection = 'toto2en';
            sourceLangLabel.textContent = 'Toto (Romanized)';
            targetLangLabel.textContent = 'English';
            sourceInput.placeholder = 'Enter Toto words or phrases (e.g., toisho hinwa, kiba, pika)...';
        } else {
            currentDirection = 'en2toto';
            sourceLangLabel.textContent = 'English';
            targetLangLabel.textContent = 'Toto (Romanized)';
            sourceInput.placeholder = 'Enter English text, words, or sentences...';
        }
        
        // Swap content if present
        const currentTargetText = targetOutput.textContent;
        if (currentTargetText && !targetOutput.classList.contains('placeholder')) {
            sourceInput.value = currentTargetText;
            updateCharCount();
            triggerTranslation();
        } else {
            sourceInput.value = '';
            clearOutput();
        }
    });

    // Input handlers
    sourceInput.addEventListener('input', () => {
        updateCharCount();
        clearTimeout(debounceTimer);
        const val = sourceInput.value.trim();
        if (!val) {
            clearOutput();
            return;
        }
        debounceTimer = setTimeout(() => {
            triggerTranslation();
        }, 300);
    });

    sourceInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
            e.preventDefault();
            triggerTranslation();
        }
    });

    translateBtn.addEventListener('click', () => {
        triggerTranslation();
    });

    clearBtn.addEventListener('click', () => {
        sourceInput.value = '';
        updateCharCount();
        clearOutput();
        sourceInput.focus();
    });

    copyBtn.addEventListener('click', () => {
        // Copy native script if present, else romanized
        const scriptText = targetScriptOutput ? targetScriptOutput.textContent : '';
        const romanText = targetOutput.textContent;
        const textToCopy = scriptText ? `${scriptText} (${romanText})` : romanText;
        if (!textToCopy || targetOutput.classList.contains('placeholder')) return;
        
        navigator.clipboard.writeText(textToCopy).then(() => {
            const orig = copyBtn.textContent;
            copyBtn.textContent = 'Copied';
            setTimeout(() => {
                copyBtn.textContent = orig;
            }, 1500);
        });
    });

    // Quick pick pill clicks
    if (pillGroup) {
        pillGroup.addEventListener('click', (e) => {
            const btn = e.target.closest('.pill');
            if (!btn) return;
            const text = btn.getAttribute('data-text');
            if (currentDirection !== 'en2toto') {
                swapBtn.click();
            }
            sourceInput.value = text;
            updateCharCount();
            triggerTranslation();
            sourceInput.focus();
        });
    }

    // Translation Request
    async function triggerTranslation() {
        const query = sourceInput.value.trim();
        if (!query) {
            clearOutput();
            return;
        }

        methodBadge.textContent = 'Translating...';
        sourceTag.textContent = '';

        try {
            const response = await fetch('/api/translate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: query,
                    direction: currentDirection
                })
            });

            if (!response.ok) throw new Error('Translation failed');
            const data = await response.json();

            if (targetScriptOutput) {
                targetScriptOutput.textContent = (currentDirection === 'en2toto' && data.toto_script) ? data.toto_script : '';
            }

            targetOutput.textContent = data.translation || '[No Translation Found]';
            targetOutput.classList.remove('placeholder');
            methodBadge.textContent = data.method || 'Engine Output';
            sourceTag.textContent = data.source ? `(${data.source})` : '';
        } catch (err) {
            if (targetScriptOutput) targetScriptOutput.textContent = '';
            targetOutput.textContent = 'Error connecting to translation engine.';
            targetOutput.classList.remove('placeholder');
            methodBadge.textContent = 'Error';
        }
    }

    function updateCharCount() {
        const len = sourceInput.value.length;
        charCount.textContent = `${len} character${len === 1 ? '' : 's'}`;
    }

    function clearOutput() {
        if (targetScriptOutput) targetScriptOutput.textContent = '';
        targetOutput.textContent = 'Translation will appear here...';
        targetOutput.classList.add('placeholder');
        methodBadge.textContent = 'Ready';
        sourceTag.textContent = '';
    }

    // Lexicon table loader and filter
    async function loadLexicon() {
        try {
            const res = await fetch('/api/dictionary?limit=200');
            allLexiconData = await res.json();
            renderLexicon(allLexiconData);
        } catch (e) {
            lexiconTbody.innerHTML = '<tr><td colspan="2" class="table-loading">Could not load lexicon data.</td></tr>';
        }
    }

    function renderLexicon(data) {
        if (!data || data.length === 0) {
            lexiconTbody.innerHTML = '<tr><td colspan="2" class="table-loading">No matching entries found.</td></tr>';
            return;
        }

        const rowsHtml = data.map(item => `
            <tr data-en="${item.english}" data-to="${item.toto}">
                <td style="font-weight: 500;">${escapeHtml(item.english)}</td>
                <td style="font-family: var(--font-serif);">${escapeHtml(item.toto)}</td>
            </tr>
        `).join('');

        lexiconTbody.innerHTML = rowsHtml;

        // Click row to translate
        lexiconTbody.querySelectorAll('tr').forEach(row => {
            row.addEventListener('click', () => {
                const en = row.getAttribute('data-en');
                if (en) {
                    if (currentDirection !== 'en2toto') swapBtn.click();
                    sourceInput.value = en;
                    updateCharCount();
                    triggerTranslation();
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                }
            });
        });
    }

    if (lexiconSearch) {
        lexiconSearch.addEventListener('input', () => {
            const q = lexiconSearch.value.trim().toLowerCase();
            if (!q) {
                renderLexicon(allLexiconData);
                return;
            }
            const filtered = allLexiconData.filter(d => 
                d.english.toLowerCase().includes(q) || d.toto.toLowerCase().includes(q)
            );
            renderLexicon(filtered);
        });
    }

    function escapeHtml(str) {
        if (!str) return '';
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Initial load
    loadLexicon();
});
