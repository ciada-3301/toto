"use client";

import React, { useState, useEffect } from "react";

const SAMPLE_CHIPS = [
  "They should not stay outside",
  "Where are you going tomorrow?",
  "I will drink water",
  "The children are playing in the park",
  "My elder brother is reading a book",
  "Good morning",
];

interface TranslationResult {
  toto: string;
  toto_script: string;
  literal_gloss: string;
  notes: string;
  reasoning: string;
}

export default function Home() {
  const [sourceText, setSourceText] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<TranslationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedType, setCopiedType] = useState<string | null>(null);

  const charCount = sourceText.length;

  const handleTranslate = async () => {
    const text = sourceText.trim();
    if (!text || loading) return;

    setLoading(true);
    setError(null);

    try {
      const res = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.error || "Translation request failed");
      }

      setResult({
        toto: data.toto || "—",
        toto_script: data.toto_script || data.toto || "—",
        literal_gloss: data.literal_gloss || "No morpheme breakdown returned.",
        notes: data.notes || "No grammatical notes returned.",
        reasoning: data.reasoning || "Reasoning trace was absorbed into the generation pass.",
      });
    } catch (err: any) {
      setError(err?.message || "Translation error");
      setResult({
        toto: "—",
        toto_script: "Translation unavailable.",
        literal_gloss: "—",
        notes: `Error: ${err?.message || err}`,
        reasoning: "No reasoning trace available due to request error.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleTranslate();
    }
  };

  const handleClear = () => {
    setSourceText("");
    setResult(null);
    setError(null);
  };

  const copyToClipboard = (text: string, type: string) => {
    if (!text || text === "—") return;
    navigator.clipboard.writeText(text).then(() => {
      setCopiedType(type);
      setTimeout(() => setCopiedType(null), 1500);
    });
  };

  const copyAll = () => {
    if (!result || !result.toto || result.toto === "—") return;
    const compiled = [
      `English:     ${sourceText.trim()}`,
      `Toto Script: ${result.toto_script}`,
      `Romanized:   ${result.toto}`,
      `Gloss:       ${result.literal_gloss}`,
      `Notes:       ${result.notes}`,
    ]
      .filter(Boolean)
      .join("\n");

    navigator.clipboard.writeText(compiled).then(() => {
      setCopiedType("all");
      setTimeout(() => setCopiedType(null), 1500);
    });
  };

  return (
    <>
      <header className="app-header">
        <div className="header-container">
          <div className="header-brand">
            <span className="header-tag">IN-CONTEXT AGENTIC REASONING ENGINE</span>
            <h1 className="header-title">Toto Linguistic Translation Agent</h1>
          </div>
          <div className="header-status">
            <span className="status-indicator"></span>
            <span className="status-label">nemotron-3-super:cloud</span>
          </div>
        </div>
      </header>

      <main className="main-content">
        {/* Input & Action Section */}
        <section className="card input-card">
          <div className="card-header">
            <span className="card-title">English Source Text</span>
            <span className="char-counter" id="char-count">
              {charCount} character{charCount === 1 ? "" : "s"}
            </span>
          </div>

          <textarea
            id="source-input"
            className="text-input"
            placeholder="Enter English sentences or words to translate..."
            rows={4}
            spellCheck={false}
            autoFocus
            value={sourceText}
            onChange={(e) => setSourceText(e.target.value)}
            onKeyDown={handleKeyDown}
          />

          <div className="card-actions">
            <div className="hint-text">Press Ctrl+Enter or click Translate</div>
            <div className="btn-group">
              <button
                type="button"
                className="btn btn-secondary"
                id="clear-btn"
                onClick={handleClear}
              >
                Clear
              </button>
              <button
                type="button"
                className="btn btn-primary"
                id="translate-btn"
                disabled={loading}
                onClick={handleTranslate}
              >
                {loading ? "Reasoning..." : "Translate"}
              </button>
            </div>
          </div>
        </section>

        {/* Reference Phrase Chips */}
        <section className="reference-section">
          <span className="reference-label">Sample Inputs:</span>
          <div className="chips-container" id="chips-container">
            {SAMPLE_CHIPS.map((chipText) => (
              <button
                key={chipText}
                type="button"
                className="chip"
                onClick={() => setSourceText(chipText)}
              >
                {chipText}
              </button>
            ))}
          </div>
        </section>

        {/* Output Display Section */}
        <section className="card output-card" id="output-card">
          <div className="card-header">
            <span className="card-title">Translation Output</span>
            <div className="copy-actions">
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={() => copyToClipboard(result?.toto_script || "", "script")}
              >
                {copiedType === "script" ? "Copied" : "Copy Script"}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={() => copyToClipboard(result?.toto || "", "roman")}
              >
                {copiedType === "roman" ? "Copied" : "Copy Roman"}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={copyAll}
              >
                {copiedType === "all" ? "Copied" : "Copy All"}
              </button>
            </div>
          </div>

          {/* Native Toto Script */}
          <div className="output-block">
            <div className="block-label">Native Toto Script (Unicode 14.0)</div>
            <div
              id="script-output"
              className={`script-display ${!result && !loading ? "placeholder" : ""}`}
            >
              {loading
                ? "Analyzing syntax and consulting Toto linguistic archive..."
                : result?.toto_script || "Translation will appear here..."}
            </div>
          </div>

          {/* Romanized Toto */}
          <div className="output-block">
            <div className="block-label">Romanized Toto</div>
            <div
              id="roman-output"
              className={`roman-display ${!result && !loading ? "placeholder" : ""}`}
            >
              {loading ? "Synthesizing..." : result?.toto || "—"}
            </div>
          </div>

          {/* Interlinear Gloss */}
          <div className="output-block" id="gloss-block">
            <div className="block-label">Interlinear Morphological Gloss</div>
            <div id="gloss-output" className="gloss-display">
              {loading ? "Deconstructing morphemes..." : result?.literal_gloss || "—"}
            </div>
          </div>

          {/* Linguistic Notes */}
          <div className="output-block" id="notes-block">
            <div className="block-label">Linguistic Synthesis Notes</div>
            <div id="notes-output" className="notes-display">
              {loading ? "Synthesizing grammatical rules..." : result?.notes || "—"}
            </div>
          </div>

          {/* Model Reasoning Trace (Collapsible) */}
          <div className="output-block" id="reasoning-block">
            <details className="reasoning-details">
              <summary className="reasoning-summary">Model Chain-of-Thought Reasoning</summary>
              <div id="reasoning-output" className="reasoning-display">
                {loading
                  ? "Awaiting model reasoning stream..."
                  : result?.reasoning || "No reasoning trace available."}
              </div>
            </details>
          </div>
        </section>
      </main>

      <footer className="app-footer">
        <div className="footer-container">
          <span>Toto Documentation Initiative & Linguistic Archive</span>
          <span>Totopara, Alipurduar, West Bengal</span>
        </div>
      </footer>
    </>
  );
}
