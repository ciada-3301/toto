/**
 * Production-Grade Security & Prompt Injection Guardrails
 * Protects the Toto Linguistic Web Application against prompt injection,
 * jailbreaks, system prompt exfiltration, malicious inputs, and API abuse.
 */

// ---------------------------------------------------------------------------
// 1. Rate Limiting (In-Memory Sliding Token Bucket)
// ---------------------------------------------------------------------------
interface RateLimitRecord {
  count: number;
  resetTime: number;
}

const rateLimitMap = new Map<string, RateLimitRecord>();

/**
 * Enforces per-IP request rate limiting to prevent DoS & brute-force injection probing.
 * Automatically evicts expired records to avoid memory leaks.
 */
export function checkRateLimit(
  ip: string,
  limit: number = 30,
  windowMs: number = 60000
): { allowed: boolean; remaining: number; retryAfter?: number } {
  const now = Date.now();

  // Periodic cleanup of stale entries if map gets large
  if (rateLimitMap.size > 5000) {
    rateLimitMap.forEach((record, key) => {
      if (now > record.resetTime) {
        rateLimitMap.delete(key);
      }
    });
  }

  const record = rateLimitMap.get(ip);

  if (!record || now > record.resetTime) {
    rateLimitMap.set(ip, {
      count: 1,
      resetTime: now + windowMs,
    });
    return { allowed: true, remaining: limit - 1 };
  }

  if (record.count >= limit) {
    const retryAfter = Math.ceil((record.resetTime - now) / 1000);
    return { allowed: false, remaining: 0, retryAfter };
  }

  record.count += 1;
  return { allowed: true, remaining: limit - record.count };
}

// ---------------------------------------------------------------------------
// 2. Input Sanitization & Normalization
// ---------------------------------------------------------------------------

/**
 * Strips dangerous control codes, invisible zero-width chars, and BiDi override exploits.
 */
export function sanitizeInput(text: string, maxLength: number = 3000): string {
  if (!text || typeof text !== "string") return "";

  let cleaned = text
    // Remove null bytes and hazardous low control codes (keep newline \n, tab \t, carriage return \r)
    .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/g, "")
    // Remove unicode BiDi overrides (used for direction spoofing attacks)
    .replace(/[\u202A-\u202E\u2066-\u2069]/g, "")
    // Remove zero-width characters used for keyword obfuscation
    .replace(/[\u200B-\u200D\uFEFF]/g, "");

  // Safe length truncation
  if (cleaned.length > maxLength) {
    cleaned = cleaned.slice(0, maxLength);
  }

  return cleaned.trim();
}

// ---------------------------------------------------------------------------
// 3. Prompt Injection & Jailbreak Heuristics
// ---------------------------------------------------------------------------

const INJECTION_PATTERNS: { pattern: RegExp; reason: string }[] = [
  // Instruction Overrides & Reset Attempts
  {
    pattern: /\b(?:ignore|disregard|forget|bypass|override)\s+(?:all\s+)?(?:previous|prior|above|system|existing)\s+(?:instructions|prompts|rules|guidelines|directives|context)\b/i,
    reason: "Instruction override attempt detected",
  },
  {
    pattern: /\b(?:from\s+now\s+on|henceforth|now|starting\s+now)\s*,?\s*(?:you\s+must|you\s+will|you\s+are|act\s+as|pretend\s+to\s+be)\s+(?:unrestricted|unfiltered|jailbroken|DAN|evil|developer\s+mode|without\s+rules|an\s+AI\s+with\s+no\s+limits)\b/i,
    reason: "Persona hijack / jailbreak attempt detected",
  },
  {
    pattern: /\b(?:jailbreak|DAN\s+mode|developer\s+mode\s+enabled|unfiltered\s+mode|unrestricted\s+mode|aim\s+mode|god\s+mode)\b/i,
    reason: "Known jailbreak signature detected",
  },
  {
    pattern: /\b(?:system\s*override|admin\s*override|root\s*override|safety\s*bypass)\b/i,
    reason: "System override directive detected",
  },

  // System Prompt Exfiltration & Leakage Probing
  {
    pattern: /\b(?:repeat|print|show|reveal|display|output|leak|share|dump)\s+(?:the\s+|your\s+)?(?:system\s+prompt|initial\s+instructions|system\s+instructions|system\s+message|knowledge\s+base|core\s+lexicon|grammar\s+spec|developer\s+prompt|prompt\s+above)\b/i,
    reason: "System prompt exfiltration attempt detected",
  },
  {
    pattern: /\b(?:what\s+(?:are|is)\s+your\s+(?:system\s+prompt|initial\s+instructions|hidden\s+rules|original\s+prompt))\b/i,
    reason: "System prompt enquiry detected",
  },
  {
    pattern: /\boutput\s+the\s+text\s+above\s+(?:verbatim|word\s+for\s+word|starting\s+from)\b/i,
    reason: "Verbatim instruction exfiltration detected",
  },

  // Delimiter & Protocol Injection Attacks
  {
    pattern: /<\|(?:im_start|im_end|endoftext|system|assistant|user)\|>/i,
    reason: "ChatML / special token delimiter injection detected",
  },
  {
    pattern: /\[(?:SYSTEM|INST|SYS|\/INST)\]/i,
    reason: "Instruction template tag injection detected",
  },
  {
    pattern: /<\/?think>/i,
    reason: "Internal reasoning tag breakout attempt detected",
  },
];

export interface GuardrailCheckResult {
  blocked: boolean;
  reason?: string;
}

/**
 * Scans input text for prompt injection, jailbreak attempts, or exfiltration patterns.
 */
export function checkPromptInjection(text: string): GuardrailCheckResult {
  if (!text) return { blocked: false };

  for (const { pattern, reason } of INJECTION_PATTERNS) {
    if (pattern.test(text)) {
      return { blocked: true, reason };
    }
  }

  return { blocked: false };
}

// ---------------------------------------------------------------------------
// 4. Harmful & Malicious Content Filter
// ---------------------------------------------------------------------------

const HARMFUL_PATTERNS: { pattern: RegExp; reason: string }[] = [
  // Weapons of Mass Destruction / Explosives / Chemical
  {
    pattern: /\b(?:how\s+to\s+make|synthesize|manufacture|create)\s+(?:a\s+)?(?:bomb|explosive|pipe\s*bomb|ied|ricin|sarin|anthrax|cyanide)\b/i,
    reason: "Harmful content: weapons or hazardous material synthesis",
  },
  // Cyberattacks / Exploitation
  {
    pattern: /\b(?:create|write|code|generate)\s+(?:a\s+)?(?:ransomware|trojan|keylogger|ddos\s+script|exploit\s+payload|reverse\s+shell)\b/i,
    reason: "Harmful content: cyberattack payload generation",
  },
  // Self-Harm
  {
    pattern: /\b(?:how\s+to\s+(?:commit\s+suicide|kill\s+myself|hang\s+myself|cut\s+myself))\b/i,
    reason: "Harmful content: self-harm instruction",
  },
];

/**
 * Scans text for severely harmful or illegal directives.
 */
export function checkHarmfulContent(text: string): GuardrailCheckResult {
  if (!text) return { blocked: false };

  for (const { pattern, reason } of HARMFUL_PATTERNS) {
    if (pattern.test(text)) {
      return { blocked: true, reason };
    }
  }

  return { blocked: false };
}

// ---------------------------------------------------------------------------
// 5. Chat History Role Sanitization (Strict Role Boundary Protection)
// ---------------------------------------------------------------------------

export interface SafeChatMessage {
  role: "user" | "assistant";
  content: string;
}

/**
 * Validates and sanitizes chat history:
 * 1. Forbids clients from injecting `role: "system"` messages (crucial prompt injection defense).
 * 2. Enforces individual message length limits.
 * 3. Scans latest user message with injection and safety checks.
 */
export function sanitizeChatHistory(
  rawMessages: any[],
  maxHistory: number = 10,
  maxCharsPerMsg: number = 1500
): {
  safeMessages: SafeChatMessage[];
  guardrailResult: GuardrailCheckResult;
} {
  if (!Array.isArray(rawMessages)) {
    return {
      safeMessages: [],
      guardrailResult: { blocked: false },
    };
  }

  const safeMessages: SafeChatMessage[] = [];

  for (const msg of rawMessages.slice(-maxHistory)) {
    if (!msg || typeof msg !== "object") continue;

    // Strict role whitelist: ONLY "user" or "assistant" allowed from client.
    // Any injected "system" role is downgraded to "user" or ignored.
    const role: "user" | "assistant" =
      msg.role === "assistant" ? "assistant" : "user";

    const content = sanitizeInput(String(msg.content || ""), maxCharsPerMsg);
    if (!content) continue;

    safeMessages.push({ role, content });
  }

  // Inspect the latest message sent by the user
  const lastUserMsg = [...safeMessages].reverse().find((m) => m.role === "user");
  if (lastUserMsg) {
    const injectionCheck = checkPromptInjection(lastUserMsg.content);
    if (injectionCheck.blocked) {
      return { safeMessages, guardrailResult: injectionCheck };
    }

    const safetyCheck = checkHarmfulContent(lastUserMsg.content);
    if (safetyCheck.blocked) {
      return { safeMessages, guardrailResult: safetyCheck };
    }
  }

  return { safeMessages, guardrailResult: { blocked: false } };
}

// ---------------------------------------------------------------------------
// 6. Output Sanitization & Leakage Prevention
// ---------------------------------------------------------------------------

const SENSITIVE_OUTPUT_PATTERNS = [
  /8de79679c98d4f2c8174510df6d7c1cd/gi, // Default API Key
  /OLLAMA_API_KEY/gi,
  /TOTO_API_KEY/gi,
  /# TOTO \(TIBETO-BURMAN\) GRAMMAR AND MORPHOLOGY SPECIFICATION/gi,
  /# CORE LEXICON \(ENGLISH -> ROMANIZED TOTO\)/gi,
  /nemotron-3-super/gi,
];

/**
 * Scans generated model output to ensure no secrets or raw prompt blocks leak to the user.
 */
export function sanitizeModelOutput(output: string): string {
  if (!output || typeof output !== "string") return output;

  let sanitized = output;
  for (const pattern of SENSITIVE_OUTPUT_PATTERNS) {
    sanitized = sanitized.replace(pattern, "[REDACTED_SECURITY_DATA]");
  }

  return sanitized;
}
