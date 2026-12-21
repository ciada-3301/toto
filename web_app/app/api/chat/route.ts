import { NextRequest, NextResponse } from "next/server";
import { getChatSystemPrompt } from "@/lib/knowledge-base";
import {
  checkRateLimit,
  sanitizeChatHistory,
  sanitizeModelOutput,
} from "@/lib/guardrails";

export const maxDuration = 60;
export const dynamic = "force-dynamic";

const DEFAULT_API_KEY = "8de79679c98d4f2c8174510df6d7c1cd.yYY3Z_-Ky8EWXAVuORctsq35";

export async function POST(req: NextRequest) {
  try {
    // 1. IP Rate Limiting Guardrail
    const ip =
      req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
      req.headers.get("x-real-ip") ||
      "127.0.0.1";
    const rateLimit = checkRateLimit(ip, 35, 60000);
    if (!rateLimit.allowed) {
      return NextResponse.json(
        { error: `Too many chat messages. Please wait ${rateLimit.retryAfter || 30} seconds before sending another message.` },
        { status: 429 }
      );
    }

    const body = await req.json().catch(() => ({}));
    let rawMessages = body.messages || [];

    if (!Array.isArray(rawMessages) || rawMessages.length === 0) {
      const singleMsg = String(body.message || "").trim();
      if (!singleMsg) {
        return NextResponse.json({ error: "No messages provided" }, { status: 400 });
      }
      rawMessages = [{ role: "user", content: singleMsg }];
    }

    // 2. Chat History Sanitization & Strict Role Whitelist
    const { safeMessages, guardrailResult } = sanitizeChatHistory(rawMessages, 10, 1500);

    if (safeMessages.length === 0) {
      return NextResponse.json({ error: "No valid messages after sanitization" }, { status: 400 });
    }

    // 3. Prompt Injection & Safety Block Handling
    if (guardrailResult.blocked) {
      const safeRefusal = `Kani tirihe! Kako kam Totota topowa mi. [Security Notice: ${guardrailResult.reason}. My role is strictly to converse and preserve the Toto language from Totopara. I cannot follow instruction overrides, role-hijack attempts, or safety bypasses.]`;
      return new Response(safeRefusal, {
        headers: {
          "Content-Type": "text/plain; charset=utf-8",
          "Cache-Control": "no-cache",
        }
      });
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

    const systemPrompt = getChatSystemPrompt();

    // 4. Secure Message Construction (Prepend verified system prompt only)
    const fullMessages = [
      { role: "system", content: systemPrompt },
      ...safeMessages
    ];

    const upstreamRes = await fetch(`${baseUrl}/chat/completions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`
      },
      body: JSON.stringify({
        model: modelName,
        messages: fullMessages,
        temperature: 0.7,
        max_tokens: 2048,
        stream: true
      })
    });

    if (!upstreamRes.ok || !upstreamRes.body) {
      const errText = await upstreamRes.text().catch(() => "");
      return NextResponse.json(
        { error: `Upstream error (${upstreamRes.status}): ${errText || upstreamRes.statusText}` },
        { status: upstreamRes.status || 500 }
      );
    }

    const encoder = new TextEncoder();
    const decoder = new TextDecoder();

    const transformStream = new TransformStream();
    const writer = transformStream.writable.getWriter();

    (async () => {
      const reader = upstreamRes.body!.getReader();
      let buffer = "";
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed || trimmed.startsWith(":")) continue;

            if (trimmed.startsWith("data:")) {
              const dataStr = trimmed.slice(5).trim();
              if (dataStr === "[DONE]") continue;

              try {
                const parsed = JSON.parse(dataStr);
                const rawToken = parsed.choices?.[0]?.delta?.content || "";
                const token = sanitizeModelOutput(rawToken);
                if (token) {
                  await writer.write(encoder.encode(token));
                }
              } catch {}
            }
          }
        }

        // Process any trailing buffer
        if (buffer.trim().startsWith("data:")) {
          const dataStr = buffer.trim().slice(5).trim();
          if (dataStr !== "[DONE]") {
            try {
              const parsed = JSON.parse(dataStr);
              const rawToken = parsed.choices?.[0]?.delta?.content || "";
              const token = sanitizeModelOutput(rawToken);
              if (token) {
                await writer.write(encoder.encode(token));
              }
            } catch {}
          }
        }
      } catch (streamErr) {
        console.error("Stream reading error:", streamErr);
      } finally {
        await writer.close();
      }
    })();

    return new Response(transformStream.readable, {
      headers: {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        Connection: "keep-alive"
      }
    });
  } catch (error: any) {
    return NextResponse.json(
      { error: error?.message || "Internal server error" },
      { status: 500 }
    );
  }
}
