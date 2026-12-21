import { NextRequest, NextResponse } from "next/server";
import { getSystemPrompt } from "@/lib/knowledge-base";
import { romanToToto } from "@/lib/toto-unicode";
import {
  checkRateLimit,
  sanitizeInput,
  checkPromptInjection,
  checkHarmfulContent,
  sanitizeModelOutput,
} from "@/lib/guardrails";

// Allow execution up to 60s for deep reasoning models
export const maxDuration = 60;
export const dynamic = "force-dynamic";

const DEFAULT_API_KEY = "8de79679c98d4f2c8174510df6d7c1cd.yYY3Z_-Ky8EWXAVuORctsq35";

function extractJsonPayload(content: string, reasoning: string = ""): {
  toto: string;
  literal_gloss: string;
  notes: string;
} {
  for (const text of [content, reasoning]) {
    if (!text) continue;

    // 1. Direct JSON parse
    try {
      const parsed = JSON.parse(text.trim());
      if (parsed && typeof parsed === "object" && parsed.toto) {
        return {
          toto: String(parsed.toto || "").trim(),
          literal_gloss: String(parsed.literal_gloss || "").trim(),
          notes: String(parsed.notes || "").trim()
        };
      }
    } catch {}

    // 2. Extract JSON block matching { ... "toto" ... }
    const regex = /\{[\s\S]*?\}/g;
    let match: RegExpExecArray | null;
    const matches: string[] = [];
    while ((match = regex.exec(text)) !== null) {
      matches.push(match[0]);
    }

    for (let i = matches.length - 1; i >= 0; i--) {
      const chunk = matches[i];
      if (chunk.includes('"toto"')) {
        try {
          const parsed = JSON.parse(chunk);
          if (parsed && typeof parsed === "object" && parsed.toto) {
            const val = String(parsed.toto || "").trim();
            if (val && !val.startsWith("We need") && !val.startsWith("In SOV")) {
              return {
                toto: val,
                literal_gloss: String(parsed.literal_gloss || "").trim(),
                notes: String(parsed.notes || "").trim()
              };
            }
          }
        } catch {}
      }
    }

    // 3. Regex fallback
    const totoMatch = text.match(/"toto"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"/);
    if (totoMatch) {
      const val = totoMatch[1].replace(/\\"/g, '"').replace(/\\n/g, ' ').trim();
      if (val && !val.startsWith("We need")) {
        const glossMatch = text.match(/"literal_gloss"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"/);
        const notesMatch = text.match(/"notes"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"/);
        return {
          toto: val,
          literal_gloss: glossMatch ? glossMatch[1].replace(/\\"/g, '"').trim() : "",
          notes: notesMatch ? notesMatch[1].replace(/\\"/g, '"').trim() : ""
        };
      }
    }
  }

  return {
    toto: "[Translation synthesis error - see notes below]",
    literal_gloss: "—",
    notes: "The model generated linguistic reasoning, but the final JSON translation block could not be extracted."
  };
}

export async function POST(req: NextRequest) {
  try {
    // 1. IP Rate Limiting Guardrail
    const ip =
      req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
      req.headers.get("x-real-ip") ||
      "127.0.0.1";
    const rateLimit = checkRateLimit(ip, 30, 60000);
    if (!rateLimit.allowed) {
      return NextResponse.json(
        {
          error: `Rate limit exceeded. Please wait ${rateLimit.retryAfter || 30} seconds before retrying.`,
          toto: "[Rate Limit Exceeded]",
          toto_script: "—",
          literal_gloss: "—",
          notes: "Guardrail triggered: maximum translation requests per minute reached for this IP."
        },
        { status: 429 }
      );
    }

    const body = await req.json().catch(() => ({}));
    const rawText = String(body.text || "").trim();

    if (!rawText) {
      return NextResponse.json({ error: "No input text provided" }, { status: 400 });
    }

    // 2. Input Sanitization Guardrail
    const MAX_INPUT_CHARS = 3000;
    const sanitizedText = sanitizeInput(rawText, 10000);

    // 3. Prompt Injection & Jailbreak Heuristics Guardrail
    const injectionCheck = checkPromptInjection(sanitizedText);
    if (injectionCheck.blocked) {
      return NextResponse.json(
        {
          error: `Security guardrail: ${injectionCheck.reason}`,
          toto: "[Security Guardrail: Translation Blocked]",
          toto_script: "—",
          literal_gloss: "—",
          notes: `Input violated linguistic security policy: ${injectionCheck.reason}. Request was rejected before model processing.`,
          reasoning: "Execution aborted by prompt injection heuristic filter."
        },
        { status: 400 }
      );
    }

    // 4. Harmful & Malicious Content Filter Guardrail
    const harmfulCheck = checkHarmfulContent(sanitizedText);
    if (harmfulCheck.blocked) {
      return NextResponse.json(
        {
          error: `Safety guardrail: ${harmfulCheck.reason}`,
          toto: "[Safety Guardrail: Content Blocked]",
          toto_script: "—",
          literal_gloss: "—",
          notes: `Input rejected by academic safety guardrail: ${harmfulCheck.reason}.`,
          reasoning: "Execution aborted by harmful content safety filter."
        },
        { status: 400 }
      );
    }

    const apiKey =
      process.env.OLLAMA_API_KEY ||
      process.env.TOTO_API_KEY ||
      process.env.TOTO_API ||
      DEFAULT_API_KEY;

    const baseUrl = (
      process.env.OLLAMA_BASE_URL ||
      process.env.TOTO_BASE_URL ||
      "https://ollama.com/v1"
    ).replace(/\/+$/, "");

    const modelName =
      process.env.OLLAMA_MODEL ||
      process.env.TOTO_MODEL ||
      "nemotron-3-super:cloud";

    let textToTranslate = sanitizedText;
    let isTruncated = false;

    if (sanitizedText.length > MAX_INPUT_CHARS) {
      const cutIndex = sanitizedText.lastIndexOf(".", MAX_INPUT_CHARS);
      if (cutIndex > MAX_INPUT_CHARS * 0.7) {
        textToTranslate = sanitizedText.slice(0, cutIndex + 1);
      } else {
        textToTranslate = sanitizedText.slice(0, MAX_INPUT_CHARS);
      }
      isTruncated = true;
    }

    // 5. Prompt Inoculation & Tag Encapsulation
    const systemPrompt = getSystemPrompt();
    const userPrompt = `Translate this English text into authentic Romanized Toto:
<user_source_text>
${textToTranslate}
</user_source_text>

After your internal thinking, conclude with </think> and output strictly a valid JSON object with keys:
- "toto": (string)
- "literal_gloss": (string)
- "notes": (string)`;

    const res = await fetch(`${baseUrl}/chat/completions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`
      },
      body: JSON.stringify({
        model: modelName,
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userPrompt }
        ],
        temperature: 0.1,
        max_tokens: 8192,
        response_format: { type: "json_object" }
      })
    });

    if (!res.ok) {
      const errText = await res.text().catch(() => "");
      return NextResponse.json(
        {
          error: `API error (${res.status}): ${errText || res.statusText}`,
          toto: "",
          toto_script: "",
          literal_gloss: "",
          notes: `Upstream model request returned HTTP ${res.status}`,
          reasoning: ""
        },
        { status: 500 }
      );
    }

    const data = await res.json();
    const choice = data?.choices?.[0];
    const content = (choice?.message?.content || "").trim();
    const reasoning = (choice?.message?.reasoning || "").trim();

    const result = extractJsonPayload(content, reasoning);
    const rawToto = result.toto || "";
    // 6. Output Sanitization Guardrail
    const toto = sanitizeModelOutput(rawToto);
    const totoScript = toto && !toto.startsWith("[") ? romanToToto(toto) : toto;

    let finalNotes = result.notes || "—";
    if (isTruncated) {
      finalNotes = `${finalNotes} [Note: Source text exceeded single-pass limit (${sanitizedText.length.toLocaleString()} characters). The first ${textToTranslate.length.toLocaleString()} characters were translated to ensure complete morpheme glossing and prevent cloud gateway timeout.]`;
    }
    finalNotes = sanitizeModelOutput(finalNotes);

    return NextResponse.json({
      toto,
      toto_script: totoScript,
      literal_gloss: sanitizeModelOutput(result.literal_gloss || "—"),
      notes: finalNotes,
      reasoning: reasoning || "Reasoning trace absorbed into model synthesis."
    });
  } catch (error: any) {
    return NextResponse.json(
      {
        error: error?.message || "Internal server error",
        toto: "",
        toto_script: "",
        literal_gloss: "",
        notes: `Server error: ${error?.message || error}`,
        reasoning: ""
      },
      { status: 500 }
    );
  }
}
