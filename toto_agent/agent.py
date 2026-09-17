import os
import sys
import re
import json
import urllib.request
import urllib.error
import argparse
from pathlib import Path

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    OpenAI = None
    HAS_OPENAI = False

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

try:
    from .config import BASE_URL, MODEL_NAME, API_KEY
    from .knowledge_base import get_system_prompt
except ImportError:
    from config import BASE_URL, MODEL_NAME, API_KEY
    from knowledge_base import get_system_prompt

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

def extract_json_payload(content: str, reasoning: str = "") -> dict:
    """
    Bulletproof extractor for the translation payload.
    Searches both message.content and message.reasoning.
    """
    for text in [content, reasoning]:
        if not text:
            continue

        # 1. Direct JSON parse
        try:
            res = json.loads(text.strip())
            if isinstance(res, dict) and res.get("toto"):
                return res
        except Exception:
            pass

        # 2. Extract JSON block containing "toto"
        # Find all JSON blocks from end to start
        matches = list(re.finditer(r'\{[\s\S]*?\}', text))
        for m in reversed(matches):
            chunk = m.group(0)
            if '"toto"' in chunk:
                try:
                    res = json.loads(chunk)
                    if isinstance(res, dict) and res.get("toto"):
                        val = res.get("toto", "").strip()
                        if val and not val.startswith("We need") and not val.startswith("In SOV"):
                            return res
                except Exception:
                    pass

        # 3. Key-value regex extraction as fallback
        toto_match = re.search(r'"toto"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
        if toto_match:
            val = toto_match.group(1).replace('\\"', '"').replace('\\n', ' ').strip()
            if val and not val.startswith("We need"):
                gloss_match = re.search(r'"literal_gloss"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
                notes_match = re.search(r'"notes"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', text)
                return {
                    "toto": val,
                    "literal_gloss": gloss_match.group(1) if gloss_match else "",
                    "notes": notes_match.group(1) if notes_match else ""
                }

    return {}

class TotoAgent:
    def __init__(self, base_url: str = BASE_URL, model_name: str = MODEL_NAME, api_key: str = API_KEY):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.api_key = api_key or "ollama"
        self.client = None
        if HAS_OPENAI and OpenAI is not None:
            try:
                self.client = OpenAI(
                    base_url=self.base_url,
                    api_key=self.api_key
                )
            except Exception:
                self.client = None
        self.system_prompt = get_system_prompt()

    def _call_api_urllib(self, messages: list) -> tuple:
        """Lightweight HTTP fallback for OpenAI-compatible completions endpoint."""
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": 8192,
            "response_format": {"type": "json_object"}
        }
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=50) as resp:
            resp_data = json.loads(resp.read().decode("utf-8"))
            choice = resp_data["choices"][0]
            msg = choice.get("message", {})
            content = (msg.get("content") or "").strip()
            reasoning = msg.get("reasoning") or ""
            return content, reasoning

    def translate(self, english_text: str) -> dict:
        """Translate an English text into Romanized Toto using in-context agentic reasoning."""
        if not english_text or not english_text.strip():
            return {"toto": "", "literal_gloss": "", "notes": ""}

        user_prompt = (
            f"Translate this English text into authentic Romanized Toto:\n"
            f"\"{english_text.strip()}\"\n\n"
            f"After your internal thinking, conclude with </think> and output strictly a valid JSON object with keys:\n"
            f"- \"toto\": (string)\n"
            f"- \"literal_gloss\": (string)\n"
            f"- \"notes\": (string)"
        )

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        if self.client:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.1,
                max_tokens=8192,
                response_format={"type": "json_object"}
            )
            choice = response.choices[0]
            content = (choice.message.content or "").strip()
            reasoning = getattr(choice.message, "reasoning", "") or ""
        else:
            content, reasoning = self._call_api_urllib(messages)

        result = extract_json_payload(content, reasoning)
        if not result or not result.get("toto"):
            result = {
                "toto": "[Translation synthesis error - see notes below]",
                "literal_gloss": "—",
                "notes": "The model generated linguistic reasoning, but the final JSON translation block could not be extracted."
            }

        # Automatically transliterate Romanized Toto to Native Toto Unicode Script
        try:
            from toto_unicode import roman_to_toto
            if not result["toto"].startswith("["):
                result["toto_script"] = roman_to_toto(result["toto"])
            else:
                result["toto_script"] = ""
        except Exception:
            result["toto_script"] = result.get("toto", "")

        result["reasoning"] = reasoning.strip() if reasoning else ""

        return result

def parse_args():
    parser = argparse.ArgumentParser(description="Toto Agentic Translation CLI")
    parser.add_argument("query", nargs="?", type=str, help="English sentence to translate")
    parser.add_argument("--interactive", "-i", action="store_true", help="Launch interactive translation session")
    return parser.parse_args()

def main():
    args = parse_args()
    
    if not API_KEY:
        print("Warning: OLLAMA_API_KEY is not set in toto_agent/.env or environment.")

    print(f"Initializing Toto Agent using {MODEL_NAME} @ {BASE_URL}...")
    agent = TotoAgent()

    # Single translation mode
    if args.query:
        print(f"\nEnglish:     {args.query}")
        result = agent.translate(args.query)
        print(f"Toto:        {result.get('toto', '')}")
        if result.get('toto_script'):
            print(f"Toto Script: {result.get('toto_script', '')}")
        if result.get('literal_gloss'):
            print(f"Gloss:       {result.get('literal_gloss')}")
        if result.get('notes'):
            print(f"Notes:       {result.get('notes')}")
        return

    # Interactive mode
    print("\n" + "=" * 60)
    print("=== Toto Agentic In-Context Translation Shell ===")
    print("Type an English phrase/sentence (or 'q'/'exit' to quit)")
    print("=" * 60 + "\n")
 
    while True:
        try:
            query = input("English > ").strip()
            if query.lower() in ["exit", "quit", "q"]:
                break
            if not query:
                continue

            print("Translating...", end="\r", flush=True)
            res = agent.translate(query)
            print(" " * 20, end="\r", flush=True)  # Clear 'Translating...'
            print(f"\nToto:        {res.get('toto', '')}")
            if res.get("toto_script"):
                print(f"Toto Script: {res.get('toto_script', '')}")
            if res.get("literal_gloss"):
                print(f"Gloss:       {res.get('literal_gloss')}")
            if res.get("notes"):
                print(f"Notes:       {res.get('notes')}")
            print("-" * 60)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

if __name__ == "__main__":
    main()
