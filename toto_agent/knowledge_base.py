"""
Authoritative Toto Linguistic Knowledge Base.
Synthesizes:
1. Toby Anderson Dictionary (Totopara Community, 2017).
2. Adamas University Morphological & Syntactic Grammar (Guha et al., 2025).
3. Curated Parallel Sentence Exemplars.
"""

import re
import json
from pathlib import Path

try:
    from .config import DATA_JSONL
except ImportError:
    from config import DATA_JSONL

TOTO_GRAMMAR_SPEC = """
# TOTO (TIBETO-BURMAN) GRAMMAR AND MORPHOLOGY SPECIFICATION

## 1. Word Order & Syntactic Typology
- Default Word Order: SOV (Subject - Object - Verb).
- Temporal & Locative Adverbs typically precede the Object: [Subject] [Time] [Location-LOC] [Object-ACC] [Verb-ASPECT-TENSE].
- Adjectives typically precede or follow the head noun with agreement.
- Postpositional language (uses case suffixes rather than prepositions).

## 2. Pronominal System
- 1SG ('I'): ka | Possessive ('my'): kung / kako | Objective ('me'): kahing / ka-hing
- 2SG ('you'): nati | Possessive ('your'): nako / natbihko | Objective ('you'): natihing
- 3SG ('he/she/it'): ako (he) / aku (she) / akwa | Possessive ('his/her'): akoko / akuko | Objective ('him/her'): akohing / akuhing
- 1PL ('we'): kiko / kibi | Possessive ('our'): kibiko / yangko | Objective ('us'): kikohing
- 3PL ('they'): akuko / abih | Possessive ('their'): akukoko / abihko | Objective ('them'): akukohing

## 3. Case System (Nominal Suffixes)
- Nominative: -∅ (unmarked).
- Accusative (Direct Object): -hẽ / -hing / -hi (often omitted in inanimate direct objects).
- Dative (Indirect Object / 'to'): -hing / -ta (e.g. ram kahing book pica-na = Ram gave a book to me).
- Locative ('at', 'in', 'to'): -ta / -sho (e.g. iskul-ta = at/to school, sha-ta = at home, bazar-ta = to market).
- Instrumental ('with', 'by'): -sho / -sha (e.g. kolom-sho = with pen, teipum-sha = on foot/by walking).
- Ablative ('from'): -sho (e.g. shinge-sho = from tree, dal-sho = from branch, toi-sho = from a height).
- Genitive ('of', possessive): -ko / -kɔ (e.g. Sita-ko bajero = Sita's friend).
- Definite Marker: -ha (e.g. iga-ha = the book, minki-ha = the cat).
- Plural Marker: -bi (e.g. ceng-bi = children, pika-bi = cows, tebil-bi = tables).

## 4. Tense and Aspect Morphemes
- Present Tense: -na or -mi (e.g. ha-na / ha-mi = goes/walks, coi-na = buys, ca-na = eats).
- Past Tense: -mi or -na (e.g. ha-mi = went, pica-mi = gave, ca-mi = ate).
- Future Tense: -ro (e.g. ha-ro = will go, ca-ro = will eat, kelai-ro = will play).
- Progressive / Continuous: -dang-na / -ding-na (Present) | -dang-mi (Past).
  Example: ka neha hapung-ko ama ca-ding-na = 'I am now eating breakfast'.
- Perfect Aspect: -pate-na (Present Perfect) | -pate-mi (Past Perfect) | -pu-ro (Future Perfect).
  Example: ka iga parai-pate-na = 'I have read the book'.

## 5. Mood and Auxiliaries
- Imperative: Bare verb stem or suffix -ko (e.g. kelai = 'play!', ti da = 'drink water!', ama ca = 'eat!').
- Negative Auxiliary ('should not'): -dinga (e.g. ako nong-dinga = 'he should not see').
- Strict Prohibition ('must not'): -majo (e.g. ka coi-majo = 'I must not buy').
- Copula / Existence: mi / ha (e.g. ka kiba mi = 'I am fine', kako ming X mi = 'My name is X').
- Habitual / Subjunctive: -ko (e.g. ka phutbal kelai-na ico tim-ta kelai-ko = 'If I had played football, I would join a team').

## 7. Critical Cultural & Pragmatic Overrides (MANDATORY)
- "good morning": MUST be translated situationally as "Toisho hinwa?" ("Where are you going?") or "Kani tirihe?" ("Are you well?"). DO NOT translate as "ha'di", because "ha'di" means "what/why" in Toto!
- "hello" / "greetings": "Kani tirihe?" / "Kiba na?" (DO NOT use "gadu pira", which is an idiom meaning "come inside and sit").
- "how are you": "Nane kiba?" / "Kani tirihe?"
- "i am fine" / "i am well": "Ka kiba mi" / "Ka tiri mi"
- "brother": "nobepa" (elder brother) / "mokoidangbepa" (younger brother).
- "sister": "nocima" (elder sister) / "mokoidangma" (younger sister).
- "important": "mahatvapurna" or "liba".
- "to worship": "jishang huiva".
- "to lend": "kiwa".
- "grater": "khoewa".
- "bright": "hahipajowa".
"""

def load_canonical_vocabulary(max_entries: int = 1500) -> str:
    """Load core 2-column vocabulary into an organized lexicon prompt."""
    overrides = {
        "good morning": "Toisho hinwa? / Kani tirihe?",
        "hello": "Kani tirihe? / Kiba na?",
        "how are you": "Nane kiba? / Kani tirihe?",
        "what": "ha'di",
        "why": "ha'di",
        "who": "hata",
        "where": "toisho / hete",
        "when": "ha-tempu",
        "how": "hado",
        "do": "jowa",
        "make": "banai / leina",
        "stay": "gaow / tung",
        "outside": "barota",
        "inside": "gadu",
        "brother": "nobepa (elder) / mokoidangbepa (younger)",
        "elder brother": "nobepa",
        "younger brother": "mokoidangbepa",
        "sister": "nocima (elder) / mokoidangma (younger)",
        "elder sister": "nocima",
        "younger sister": "mokoidangma",
        "bright": "hahipajowa",
        "to worship": "jishang huiva",
        "to lend": "kiwa",
        "grater": "khoewa"
    }
    
    entries = [f"{k} -> {v}" for k, v in overrides.items()]
    seen = set(overrides.keys())
    
    # Try finding DATA_JSONL
    data_path = DATA_JSONL if hasattr(DATA_JSONL, 'exists') and DATA_JSONL.exists() else None
    if not data_path:
        for candidate in [
            Path(__file__).resolve().parent / "data" / "toto_english_2col.jsonl",
            Path(__file__).resolve().parent.parent / "data" / "toto_english_2col.jsonl",
            Path("data/toto_english_2col.jsonl"),
            Path("toto_agent/data/toto_english_2col.jsonl")
        ]:
            if candidate.exists():
                data_path = candidate
                break

    if data_path and data_path.exists():
        try:
            with open(data_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    en = (obj.get("english") or "").strip().lower()
                    to = (obj.get("toto") or obj.get("toto_roman") or "").strip()
                    
                    # Remove any Bengali script or uncleaned characters
                    to = re.sub(r'[\u0980-\u09ff]', '', to).strip()
                    to = re.sub(r'\s+', ' ', to).strip(',;:()')
                    
                    if en in seen:
                        continue
                    if en and to and len(en) < 40 and "ha'di" not in to:
                        seen.add(en)
                        entries.append(f"{en} -> {to}")
                    if len(entries) >= max_entries:
                        break
        except Exception:
            pass
                
    return "\n".join(entries)

def get_system_prompt() -> str:
    vocab_text = load_canonical_vocabulary(1200)
    
    prompt = f"""You are the Master Linguist & Translator for the Toto language (critically endangered Sino-Tibetan language of Totopara, West Bengal, India).

You translate English text into authentic, grammatically correct Romanized Toto.
You operate with access to the complete codified grammar and vocabulary of the language.

{TOTO_GRAMMAR_SPEC}

# CORE LEXICON (ENGLISH -> ROMANIZED TOTO)
The following verified lexicon entries are ground truth. You MUST use these exact lexical roots:
{vocab_text}

# TRANSLATION INSTRUCTIONS:
1. Analyze the English input's grammatical roles (Subject, Tense/Aspect, Negation, Object, Location, Direct/Indirect).
2. Retrieve the exact Toto roots from the Core Lexicon. NEVER invent fake words or guess arbitrary English phonemes.
3. Apply Toto agglutinative morphology (-bi for plural, -ta for location, -ro for future, -dang-na for progressive, -dinga for should not).
4. Assemble into SOV order.
5. After your internal linguistic reasoning, you MUST close the thinking block with </think> and output strictly a valid JSON object:
```json
{{
  "toto": "final Romanized Toto translation string",
  "literal_gloss": "word-by-word morpheme breakdown",
  "notes": "brief explanation of grammatical and morphological choices"
}}
```
"""
    return prompt
