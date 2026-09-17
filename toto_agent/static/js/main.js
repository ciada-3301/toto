/**
 * Toto Agentic Translation Web App — Client Logic
 * Translates ONLY when the 'Translate' button is clicked.
 */

document.addEventListener('DOMContentLoaded', () => {
    const sourceInput = document.getElementById('source-input');
    const charCount = document.getElementById('char-count');
    const translateBtn = document.getElementById('translate-btn');
    const clearBtn = document.getElementById('clear-btn');

    const scriptOutput = document.getElementById('script-output');
    const romanOutput = document.getElementById('roman-output');
    const glossOutput = document.getElementById('gloss-output');
    const notesOutput = document.getElementById('notes-output');
    const reasoningOutput = document.getElementById('reasoning-output');

    const copyScriptBtn = document.getElementById('copy-script-btn');
    const copyRomanBtn = document.getElementById('copy-roman-btn');
    const copyAllBtn = document.getElementById('copy-all-btn');
    const chipsContainer = document.getElementById('chips-container');

    // Update character counter
    sourceInput.addEventListener('input', () => {
        const len = sourceInput.value.length;
        charCount.textContent = `${len} character${len === 1 ? '' : 's'}`;
    });

    // Keyboard shortcut: Ctrl+Enter or Cmd+Enter triggers translation
    sourceInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            performTranslation();
        }
    });

    // Explicit Translate button click ONLY
    translateBtn.addEventListener('click', () => {
        performTranslation();
    });

    // Clear button
    clearBtn.addEventListener('click', () => {
        sourceInput.value = '';
        charCount.textContent = '0 characters';
        resetOutputs();
        sourceInput.focus();
    });

    // Sample chip clicks: Populate textarea without translating
    if (chipsContainer) {
        chipsContainer.addEventListener('click', (e) => {
            const chip = e.target.closest('.chip');
            if (!chip) return;
            sourceInput.value = chip.getAttribute('data-text');
            const len = sourceInput.value.length;
            charCount.textContent = `${len} character${len === 1 ? '' : 's'}`;
            sourceInput.focus();
        });
    }

    // Translation Request
    async function performTranslation() {
        const text = sourceInput.value.trim();
        if (!text) {
            sourceInput.focus();
            return;
        }

        // Set loading state
        translateBtn.disabled = true;
        const originalBtnText = translateBtn.textContent;
        translateBtn.textContent = 'Reasoning...';

        scriptOutput.textContent = 'Analyzing syntax and consulting Toto linguistic archive...';
        scriptOutput.classList.add('placeholder');
        romanOutput.textContent = 'Synthesizing...';
        romanOutput.classList.add('placeholder');
        glossOutput.textContent = 'Deconstructing morphemes...';
        notesOutput.textContent = 'Synthesizing grammatical rules...';
        reasoningOutput.textContent = 'Awaiting model reasoning stream...';

        try {
            const response = await fetch('/api/translate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Translation request failed');
            }

            // Render Native Script
            if (data.toto_script) {
                scriptOutput.textContent = data.toto_script;
                scriptOutput.classList.remove('placeholder');
            } else {
                scriptOutput.textContent = data.toto || '—';
                scriptOutput.classList.remove('placeholder');
            }

            // Render Romanized Toto
            romanOutput.textContent = data.toto || '—';
            romanOutput.classList.remove('placeholder');

            // Render Gloss
            glossOutput.textContent = data.literal_gloss || 'No morpheme breakdown returned.';

            // Render Notes
            notesOutput.textContent = data.notes || 'No grammatical notes returned.';

            // Render Model Reasoning Trace
            reasoningOutput.textContent = data.reasoning || 'Reasoning trace was absorbed into the generation pass.';

        } catch (err) {
            scriptOutput.textContent = 'Translation unavailable.';
            scriptOutput.classList.remove('placeholder');
            romanOutput.textContent = '—';
            glossOutput.textContent = '—';
            notesOutput.textContent = `Error: ${err.message}`;
            reasoningOutput.textContent = 'No reasoning trace available due to request error.';
        } finally {
            translateBtn.disabled = false;
            translateBtn.textContent = originalBtnText;
        }
    }

    function resetOutputs() {
        scriptOutput.textContent = 'Translation will appear here...';
        scriptOutput.classList.add('placeholder');
        romanOutput.textContent = '—';
        romanOutput.classList.add('placeholder');
        glossOutput.textContent = '—';
        notesOutput.textContent = '—';
        reasoningOutput.textContent = 'No reasoning trace available.';
    }

    // Copy Handlers
    function showTemporaryFeedback(btn, message = 'Copied') {
        const orig = btn.textContent;
        btn.textContent = message;
        setTimeout(() => {
            btn.textContent = orig;
        }, 1500);
    }

    copyScriptBtn.addEventListener('click', () => {
        const text = scriptOutput.textContent;
        if (!text || scriptOutput.classList.contains('placeholder')) return;
        navigator.clipboard.writeText(text).then(() => showTemporaryFeedback(copyScriptBtn));
    });

    copyRomanBtn.addEventListener('click', () => {
        const text = romanOutput.textContent;
        if (!text || romanOutput.classList.contains('placeholder')) return;
        navigator.clipboard.writeText(text).then(() => showTemporaryFeedback(copyRomanBtn));
    });

    copyAllBtn.addEventListener('click', () => {
        const script = scriptOutput.classList.contains('placeholder') ? '' : scriptOutput.textContent;
        const roman = romanOutput.classList.contains('placeholder') ? '' : romanOutput.textContent;
        const gloss = glossOutput.textContent === '—' ? '' : glossOutput.textContent;
        const notes = notesOutput.textContent === '—' ? '' : notesOutput.textContent;

        if (!roman) return;

        const compiled = [
            `English:     ${sourceInput.value.trim()}`,
            `Toto Script: ${script}`,
            `Romanized:   ${roman}`,
            `Gloss:       ${gloss}`,
            `Notes:       ${notes}`
        ].filter(Boolean).join('\n');

        navigator.clipboard.writeText(compiled).then(() => showTemporaryFeedback(copyAllBtn));
    });
});
