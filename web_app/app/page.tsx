"use client";

import React, { useState, useEffect, useRef } from "react";
import { romanToToto } from "@/lib/toto-unicode";

const SAMPLE_CHIPS = [
  "They should not stay outside",
  "Where are you going tomorrow?",
  "I will drink water",
  "The children are playing in the park",
  "My elder brother is reading a book",
  "Good morning",
];

const CHAT_STARTERS = [
  "Good morning! How are you?",
  "What is your name?",
  "Where are you going today?",
  "I am hungry, let us eat food",
  "Tell me about Totopara village",
  "Who lives in your house?",
];

interface TranslationResult {
  toto: string;
  toto_script: string;
  literal_gloss: string;
  notes: string;
  reasoning: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  showScript?: boolean;
}

export default function Home() {
  const [activeTab, setActiveTab] = useState<"translate" | "chat">("translate");

  // Translation State
  const [sourceText, setSourceText] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<TranslationResult | null>(null);
  const [copiedType, setCopiedType] = useState<string | null>(null);
  const charCount = sourceText.length;

  // Chat State
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [isChatStreaming, setIsChatStreaming] = useState(false);
  const [copiedChatId, setCopiedChatId] = useState<string | null>(null);
  const chatBottomRef = useRef<HTMLDivElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);

  // Voice Input State
  const [isListeningTranslate, setIsListeningTranslate] = useState(false);
  const [isListeningChat, setIsListeningChat] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const recognitionRef = useRef<any>(null);
  const translateBaseTextRef = useRef<string>("");
  const chatBaseTextRef = useRef<string>("");
  const isListeningTranslateRef = useRef<boolean>(false);
  const isListeningChatRef = useRef<boolean>(false);
  const networkErrorCountRef = useRef<number>(0);

  // Speech Recognition Helpers
  const getSpeechRecognition = () => {
    if (typeof window === "undefined") return null;
    return (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition || null;
  };

  const isBraveBrowser = () => {
    if (typeof window === "undefined") return false;
    return Boolean((navigator as any).brave || (window as any).chrome?.brave);
  };

  const showVoiceNotice = (msg: string) => {
    setVoiceNotice(msg);
    setTimeout(() => {
      setVoiceNotice((prev) => (prev === msg ? null : prev));
    }, 6000);
  };

  const stopAllSpeech = () => {
    isListeningTranslateRef.current = false;
    isListeningChatRef.current = false;
    networkErrorCountRef.current = 0;
    if (recognitionRef.current) {
      const rec = recognitionRef.current;
      recognitionRef.current = null;
      // Detach handlers before aborting so no spurious error/end events trigger
      rec.onerror = null;
      rec.onend = null;
      rec.onresult = null;
      try {
        rec.abort();
      } catch (e) {}
    }
    setIsListeningTranslate(false);
    setIsListeningChat(false);
  };

  // Stop speech recognition on tab change
  useEffect(() => {
    stopAllSpeech();
  }, [activeTab]);

  // Clean up on component unmount
  useEffect(() => {
    return () => {
      stopAllSpeech();
    };
  }, []);

  const startListeningTranslateSession = () => {
    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition || !isListeningTranslateRef.current) return;

    try {
      if (recognitionRef.current) {
        const oldRec = recognitionRef.current;
        recognitionRef.current = null;
        oldRec.onerror = null;
        oldRec.onend = null;
        oldRec.onresult = null;
        try {
          oldRec.abort();
        } catch (e) {}
      }

      const recognition = new SpeechRecognition();
      // Use continuous = false to prevent Chromium persistent WebSocket drops and cloud timeout network errors
      recognition.continuous = false;
      recognition.interimResults = true;
      recognition.lang = "en-US";
      recognition.maxAlternatives = 1;

      let currentSessionTranscript = "";

      recognition.onstart = () => {
        if (isListeningTranslateRef.current) {
          setIsListeningTranslate(true);
        }
      };

      recognition.onresult = (event: any) => {
        let finalChunk = "";
        let interimChunk = "";

        for (let i = 0; i < event.results.length; i++) {
          const item = event.results[i];
          if (item.isFinal) {
            finalChunk += item[0].transcript;
          } else {
            interimChunk += item[0].transcript;
          }
        }

        currentSessionTranscript = (finalChunk + (interimChunk ? " " + interimChunk : "")).trim();
        const base = translateBaseTextRef.current.trim();
        const combined = base ? `${base} ${currentSessionTranscript}` : currentSessionTranscript;
        setSourceText(combined);

        if (finalChunk.trim()) {
          networkErrorCountRef.current = 0;
        }
      };

      recognition.onerror = (event: any) => {
        console.warn("Translate speech error:", event.error);
        // "aborted" and "no-speech" are natural, intentional events (not errors to display to users)
        if (event.error === "no-speech" || event.error === "aborted") {
          return;
        }

        if (event.error === "not-allowed") {
          showVoiceNotice("Microphone access was denied. Please allow microphone access in your browser address bar.");
          stopAllSpeech();
          return;
        }

        if (event.error === "network") {
          networkErrorCountRef.current += 1;
          if (networkErrorCountRef.current < 2 && isListeningTranslateRef.current) {
            // Fast transient retry
            setTimeout(() => {
              if (isListeningTranslateRef.current) {
                startListeningTranslateSession();
              }
            }, 300);
            return;
          }

          if (isBraveBrowser()) {
            showVoiceNotice("Brave Browser blocks Google speech servers by default. Please test in Google Chrome or Edge for voice input.");
          } else {
            showVoiceNotice("Speech network error: The browser cannot reach Google's speech service. Please ensure mic is enabled and test in Google Chrome or Edge.");
          }
          stopAllSpeech();
          return;
        }

        if (event.error === "audio-capture") {
          showVoiceNotice("No microphone found. Please ensure your microphone is plugged in and enabled.");
          stopAllSpeech();
          return;
        }

        stopAllSpeech();
      };

      recognition.onend = () => {
        // Commit text from this utterance to the base buffer
        if (currentSessionTranscript.trim()) {
          const base = translateBaseTextRef.current.trim();
          translateBaseTextRef.current = base ? `${base} ${currentSessionTranscript}` : currentSessionTranscript;
        }

        // Seamlessly chain next utterance if still in listening mode
        if (isListeningTranslateRef.current) {
          setTimeout(() => {
            if (isListeningTranslateRef.current) {
              startListeningTranslateSession();
            }
          }, 60);
        } else {
          setIsListeningTranslate(false);
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err: any) {
      console.error("Failed to start speech recognition:", err);
      showVoiceNotice("Could not start microphone. Please check your browser audio settings.");
      stopAllSpeech();
    }
  };

  const toggleVoiceTranslate = () => {
    if (isListeningTranslate) {
      stopAllSpeech();
      return;
    }

    stopAllSpeech();

    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition) {
      showVoiceNotice("Voice dictation requires Google Chrome, Microsoft Edge, or Safari.");
      return;
    }

    translateBaseTextRef.current = sourceText;
    isListeningTranslateRef.current = true;
    setIsListeningTranslate(true);
    networkErrorCountRef.current = 0;

    startListeningTranslateSession();
  };

  const startListeningChatSession = () => {
    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition || !isListeningChatRef.current) return;

    try {
      if (recognitionRef.current) {
        const oldRec = recognitionRef.current;
        recognitionRef.current = null;
        oldRec.onerror = null;
        oldRec.onend = null;
        oldRec.onresult = null;
        try {
          oldRec.abort();
        } catch (e) {}
      }

      const recognition = new SpeechRecognition();
      // Use continuous = false to prevent Chromium persistent WebSocket drops and cloud timeout network errors
      recognition.continuous = false;
      recognition.interimResults = true;
      recognition.lang = "en-US";
      recognition.maxAlternatives = 1;

      let currentSessionTranscript = "";

      recognition.onstart = () => {
        if (isListeningChatRef.current) {
          setIsListeningChat(true);
        }
      };

      recognition.onresult = (event: any) => {
        let finalChunk = "";
        let interimChunk = "";

        for (let i = 0; i < event.results.length; i++) {
          const item = event.results[i];
          if (item.isFinal) {
            finalChunk += item[0].transcript;
          } else {
            interimChunk += item[0].transcript;
          }
        }

        currentSessionTranscript = (finalChunk + (interimChunk ? " " + interimChunk : "")).trim();
        const base = chatBaseTextRef.current.trim();
        const combined = base ? `${base} ${currentSessionTranscript}` : currentSessionTranscript;
        setChatInput(combined);

        if (finalChunk.trim()) {
          networkErrorCountRef.current = 0;
        }
      };

      recognition.onerror = (event: any) => {
        console.warn("Chat speech error:", event.error);
        // "aborted" and "no-speech" are natural, intentional events (not errors to display to users)
        if (event.error === "no-speech" || event.error === "aborted") {
          return;
        }

        if (event.error === "not-allowed") {
          showVoiceNotice("Microphone access was denied. Please allow microphone access in your browser address bar.");
          stopAllSpeech();
          return;
        }

        if (event.error === "network") {
          networkErrorCountRef.current += 1;
          if (networkErrorCountRef.current < 2 && isListeningChatRef.current) {
            // Fast transient retry
            setTimeout(() => {
              if (isListeningChatRef.current) {
                startListeningChatSession();
              }
            }, 300);
            return;
          }

          if (isBraveBrowser()) {
            showVoiceNotice("Brave Browser blocks Google speech servers by default. Please test in Google Chrome or Edge for voice input.");
          } else {
            showVoiceNotice("Speech network error: The browser cannot reach Google's speech service. Please ensure mic is enabled and test in Google Chrome or Edge.");
          }
          stopAllSpeech();
          return;
        }

        if (event.error === "audio-capture") {
          showVoiceNotice("No microphone found. Please ensure your microphone is plugged in and enabled.");
          stopAllSpeech();
          return;
        }

        stopAllSpeech();
      };

      recognition.onend = () => {
        // Commit text from this utterance to the base buffer
        if (currentSessionTranscript.trim()) {
          const base = chatBaseTextRef.current.trim();
          chatBaseTextRef.current = base ? `${base} ${currentSessionTranscript}` : currentSessionTranscript;
        }

        // Seamlessly chain next utterance if still in listening mode
        if (isListeningChatRef.current) {
          setTimeout(() => {
            if (isListeningChatRef.current) {
              startListeningChatSession();
            }
          }, 60);
        } else {
          setIsListeningChat(false);
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err: any) {
      console.error("Failed to start speech recognition:", err);
      showVoiceNotice("Could not start microphone. Please check your browser audio settings.");
      stopAllSpeech();
    }
  };

  const toggleVoiceChat = () => {
    if (isListeningChat) {
      stopAllSpeech();
      return;
    }

    stopAllSpeech();

    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition) {
      showVoiceNotice("Voice dictation requires Google Chrome, Microsoft Edge, or Safari.");
      return;
    }

    chatBaseTextRef.current = chatInput;
    isListeningChatRef.current = true;
    setIsListeningChat(true);
    networkErrorCountRef.current = 0;

    startListeningChatSession();
  };

  // Auto-scroll chat to bottom
  useEffect(() => {
    if (activeTab === "chat") {
      chatBottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isChatStreaming, activeTab]);

  // -------------------------------------------------------------
  // Translate Handlers
  // -------------------------------------------------------------
  const handleTranslate = async () => {
    stopAllSpeech();
    const text = sourceText.trim();
    if (!text || loading) return;

    setLoading(true);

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

  const handleTranslateKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleTranslate();
    }
  };

  const handleClearTranslate = () => {
    stopAllSpeech();
    setSourceText("");
    setResult(null);
  };

  const copyTranslateToClipboard = (text: string, type: string) => {
    if (!text || text === "—") return;
    navigator.clipboard.writeText(text).then(() => {
      setCopiedType(type);
      setTimeout(() => setCopiedType(null), 1500);
    });
  };

  const copyAllTranslate = () => {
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

  // -------------------------------------------------------------
  // Chat Handlers (Streaming)
  // -------------------------------------------------------------
  const handleSendChat = async (promptOverride?: string) => {
    stopAllSpeech();
    const textToSend = (promptOverride || chatInput).trim();
    if (!textToSend || isChatStreaming) return;

    const userMessage: ChatMessage = {
      id: "user-" + Date.now(),
      role: "user",
      content: textToSend,
    };

    const assistantId = "assistant-" + (Date.now() + 1);
    const initialAssistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      showScript: false,
    };

    const updatedMessages = [...messages, userMessage];
    setMessages([...updatedMessages, initialAssistantMessage]);
    setChatInput("");
    setIsChatStreaming(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: updatedMessages.map((m) => ({
            role: m.role,
            content: m.content,
          })),
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`Chat API error (${response.status})`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let streamedText = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        streamedText += chunk;

        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantId ? { ...msg, content: streamedText } : msg
          )
        );
      }
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantId
            ? {
                ...msg,
                content:
                  msg.content ||
                  `Kiba ma mi (Error: Could not reach Toto reasoning engine).`,
              }
            : msg
        )
      );
    } finally {
      setIsChatStreaming(false);
    }
  };

  const handleChatKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleSendChat();
    }
  };

  const toggleScriptMode = (msgId: string) => {
    setMessages((prev) =>
      prev.map((m) =>
        m.id === msgId ? { ...m, showScript: !m.showScript } : m
      )
    );
  };

  const copyChatMessage = (msg: ChatMessage) => {
    const textToCopy = msg.showScript
      ? romanToToto(msg.content)
      : msg.content;
    if (!textToCopy) return;

    navigator.clipboard.writeText(textToCopy).then(() => {
      setCopiedChatId(msg.id);
      setTimeout(() => setCopiedChatId(null), 1500);
    });
  };

  return (
    <>
      {/* Top Navigation Header - Flush at top: 0 */}
      <header className="app-header">
        <div className="header-container">
          <div className="header-brand">
            <img
              src="/adamas-logo.png"
              alt="Adamas University Logo"
              className="institution-logo"
            />
            <div className="institution-text">
              <span className="inst-init">An Initiative of</span>
              <span className="inst-dept">Centre of Excellence in AI</span>
              <span className="inst-univ">Adamas University</span>
            </div>
          </div>

          <nav className="header-dock" aria-label="Application Mode">
            <button
              type="button"
              className={`dock-btn ${activeTab === "translate" ? "active" : ""}`}
              onClick={() => setActiveTab("translate")}
            >
              <span className="dock-icon">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="m5 8 6 6" />
                  <path d="m4 14 6-6 2-3" />
                  <path d="M2 5h12" />
                  <path d="M7 2h1" />
                  <path d="m22 22-5-10-5 10" />
                  <path d="M14 18h6" />
                </svg>
              </span>
              Translate
            </button>

            <button
              type="button"
              className={`dock-btn ${activeTab === "chat" ? "active" : ""}`}
              onClick={() => setActiveTab("chat")}
            >
              <span className="dock-icon">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                </svg>
              </span>
              Chat
            </button>
          </nav>

          <div className="header-status">
            <span className="status-indicator"></span>
            <span className="status-label">nemotron-3-super:cloud</span>
          </div>
        </div>
      </header>

      <main className="main-content">
        {/* ========================================================= */}
        {/* TAB 1: TRANSLATE VIEW                                      */}
        {/* ========================================================= */}
        {activeTab === "translate" && (
          <>
            {/* Input & Action Section */}
            <section className="card input-card">
              <div className="card-header">
                <span className="card-title">English Source Text</span>
                <span className="char-counter" id="char-count">
                  {charCount.toLocaleString()} character{charCount === 1 ? "" : "s"}
                  {charCount > 3000 && (
                    <span style={{ color: "#b45309", marginLeft: "6px", fontWeight: 500 }}>
                      (Recommended: up to 3,000 chars for full gloss)
                    </span>
                  )}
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
                onKeyDown={handleTranslateKeyDown}
              />

              <div className="card-actions">
                <div className="hint-text">
                  {isListeningTranslate ? (
                    <span className="listening-indicator">
                      <span className="recording-dot"></span> Listening to English speech... Speak now
                    </span>
                  ) : (
                    "Press Ctrl+Enter or click Translate"
                  )}
                </div>
                <div className="btn-group">
                  <button
                    type="button"
                    className={`btn btn-secondary voice-btn ${isListeningTranslate ? "listening" : ""}`}
                    onClick={toggleVoiceTranslate}
                    title={isListeningTranslate ? "Click to stop listening" : "Input English by voice"}
                    aria-label="Voice input"
                  >
                    <svg
                      width="15"
                      height="15"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                      <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                      <line x1="12" y1="19" x2="12" y2="22" />
                    </svg>
                    <span>{isListeningTranslate ? "Stop Voice" : "Voice Input"}</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    id="clear-btn"
                    onClick={handleClearTranslate}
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
                    onClick={() => copyTranslateToClipboard(result?.toto_script || "", "script")}
                  >
                    {copiedType === "script" ? "Copied" : "Copy Script"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-secondary"
                    onClick={() => copyTranslateToClipboard(result?.toto || "", "roman")}
                  >
                    {copiedType === "roman" ? "Copied" : "Copy Roman"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-secondary"
                    onClick={copyAllTranslate}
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
          </>
        )}

        {/* ========================================================= */}
        {/* TAB 2: CHAT VIEW (Streaming & Script Toggle)               */}
        {/* ========================================================= */}
        {activeTab === "chat" && (
          <div className="chat-container">
            {messages.length === 0 ? (
              <div className="chat-empty-state">
                <h2 className="chat-empty-title">Chat in Toto</h2>
                <p className="chat-empty-desc">
                  Converse directly in Romanized Toto with an agentic speaker from Totopara.
                  Instantly convert any message into native Toto Unicode 14.0 script.
                </p>

                {/* ChatGPT homescreen single-line rounded pill input */}
                <form
                  className="chat-pill-form homescreen"
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendChat();
                  }}
                >
                  <input
                    ref={chatInputRef}
                    type="text"
                    className="chat-pill-input"
                    placeholder={isListeningChat ? "Listening to English speech... Speak now" : "Message Chat in Toto..."}
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={handleChatKeyDown}
                    disabled={isChatStreaming}
                    autoFocus
                  />
                  <button
                    type="button"
                    className={`chat-pill-mic ${isListeningChat ? "listening" : ""}`}
                    onClick={toggleVoiceChat}
                    disabled={isChatStreaming}
                    title={isListeningChat ? "Click to stop listening" : "Voice input (English speech)"}
                    aria-label="Voice input"
                  >
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                      <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                      <line x1="12" y1="19" x2="12" y2="22" />
                    </svg>
                  </button>
                  <button
                    type="submit"
                    className="chat-pill-send"
                    disabled={!chatInput.trim() || isChatStreaming}
                    aria-label="Send message"
                  >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <line x1="12" y1="19" x2="12" y2="5"></line>
                      <polyline points="5 12 12 5 19 12"></polyline>
                    </svg>
                  </button>
                </form>

                <div className="chat-starters-wrapper">
                  <div className="chat-suggestions-title">Conversation Starters</div>
                  <div className="chips-container" style={{ justifyContent: "center" }}>
                    {CHAT_STARTERS.map((starter) => (
                      <button
                        key={starter}
                        type="button"
                        className="chip"
                        onClick={() => handleSendChat(starter)}
                      >
                        {starter}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <>
                <div className="chat-messages">
                  {messages.map((msg) => (
                    <div key={msg.id} className={`chat-row ${msg.role}`}>
                      <div className={`chat-bubble ${msg.role}-bubble`}>
                        <div
                          className={`bubble-content ${
                            msg.role === "assistant"
                              ? msg.showScript
                                ? "script-mode"
                                : "roman-mode"
                              : ""
                          }`}
                        >
                          {msg.role === "assistant" && msg.showScript
                            ? romanToToto(msg.content)
                            : msg.content}
                          {msg.role === "assistant" &&
                            isChatStreaming &&
                            msg.id === messages[messages.length - 1]?.id && (
                              <span className="streaming-cursor"></span>
                            )}
                        </div>

                        {msg.role === "assistant" && (
                          <div className="bubble-footer-actions">
                            <button
                              type="button"
                              className={`bubble-btn ${msg.showScript ? "active-script" : ""}`}
                              onClick={() => toggleScriptMode(msg.id)}
                              title={msg.showScript ? "Show Romanized text" : "Convert to native Toto Unicode Script"}
                            >
                              {msg.showScript ? (
                                <>
                                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                                    <polyline points="4 7 4 4 20 4 20 7" />
                                    <line x1="9" y1="20" x2="15" y2="20" />
                                    <line x1="12" y1="4" x2="12" y2="20" />
                                  </svg>
                                  Show Roman
                                </>
                              ) : (
                                <>
                                  <span className="toto-glyph-badge">𞊔𞊭</span>
                                  Convert to Toto Script
                                </>
                              )}
                            </button>

                            <button
                              type="button"
                              className="bubble-btn"
                              onClick={() => copyChatMessage(msg)}
                            >
                              {copiedChatId === msg.id ? "Copied" : "Copy"}
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                  <div ref={chatBottomRef} />
                </div>

                {/* Sticky ChatGPT-style Pill Input Bar */}
                <div className="chat-input-sticky-wrapper">
                  <form
                    className="chat-pill-form"
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSendChat();
                    }}
                  >
                    <input
                      ref={chatInputRef}
                      type="text"
                      className="chat-pill-input"
                      placeholder={isListeningChat ? "Listening to English speech... Speak now" : "Message Chat in Toto..."}
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyDown={handleChatKeyDown}
                      disabled={isChatStreaming}
                      autoFocus
                    />
                    <button
                      type="button"
                      className={`chat-pill-mic ${isListeningChat ? "listening" : ""}`}
                      onClick={toggleVoiceChat}
                      disabled={isChatStreaming}
                      title={isListeningChat ? "Click to stop listening" : "Voice input (English speech)"}
                      aria-label="Voice input"
                    >
                      <svg
                        width="16"
                        height="16"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                        <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                        <line x1="12" y1="19" x2="12" y2="22" />
                      </svg>
                    </button>
                    <button
                      type="submit"
                      className="chat-pill-send"
                      disabled={!chatInput.trim() || isChatStreaming}
                      aria-label="Send message"
                    >
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                        <line x1="12" y1="19" x2="12" y2="5"></line>
                        <polyline points="5 12 12 5 19 12"></polyline>
                      </svg>
                    </button>
                  </form>
                  <div className="chat-pill-disclaimer">
                    Press <strong>Enter</strong> to send. Responses synthesized via Toto Linguistic Reasoning Engine.
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* Floating Voice Notification Toast */}
        {voiceNotice && (
          <div className="voice-notification-banner">
            <span>{voiceNotice}</span>
            <button
              type="button"
              onClick={() => setVoiceNotice(null)}
              className="notice-close-btn"
              aria-label="Dismiss notification"
            >
              ✕
            </button>
          </div>
        )}
      </main>

      <footer className="app-footer">
        <div className="footer-container">
          <span>Centre of Excellence in AI · Adamas University</span>
          <span>Toto Documentation Initiative & Linguistic Archive · Totopara</span>
        </div>
      </footer>
    </>
  );
}
