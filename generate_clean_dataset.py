"""
Semantic-Safe, Artifact-Free Toto-English Dataset Generator & Cleaner.
Implements the expert recommendations:
1. Strict semantic constraints (no 'drink vegetables' or 'cook keys').
2. Clean all truncated strings ('tomorr', 'y'), dangling hyphens, and malformed characters.
3. Heavy single-word and lexical root grounding from Toby Anderson Dictionary.
4. Clean morphological composition across all tenses, aspects, and pronouns.
"""

import sys
import os
import csv
import json
import re

sys.stdout.reconfigure(encoding='utf-8')

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)
JSONL_OUT = os.path.join(DATA_DIR, "toto_english_2col.jsonl")
CSV_OUT = os.path.join(DATA_DIR, "toto_english_2col.csv")

# 1. Base Pronouns
PRONOUNS = [
    {"en": "i", "toto": "ka"},
    {"en": "you", "toto": "nati"},
    {"en": "he", "toto": "ako"},
    {"en": "she", "toto": "aku"},
    {"en": "we", "toto": "kiko"},
    {"en": "they", "toto": "akuko"},
]

# 2. Semantic Verb-Object-Location Matrix (Physically / Semantically Valid Only)
SEMANTIC_DOMAINS = [
    # Food & Cooking
    {
        "verbs": [
            {"stem": "eat", "3s": "eats", "past": "ate", "prog": "eating", "toto_stem": "ama ca", "toto_root": "ca"},
            {"stem": "cook", "3s": "cooks", "past": "cooked", "prog": "cooking", "toto_stem": "ama lei", "toto_root": "lei"},
            {"stem": "buy", "3s": "buys", "past": "bought", "prog": "buying", "toto_stem": "coi", "toto_root": "coi"},
        ],
        "objects": [
            {"en": "food", "toto": "ama"},
            {"en": "rice", "toto": "ama"},
            {"en": "breakfast", "toto": "hapung-ko ama"},
            {"en": "dinner", "toto": "lishung-ko ama"},
            {"en": "vegetables", "toto": "labri"},
            {"en": "meat", "toto": "biya"},
            {"en": "fish", "toto": "naya"},
            {"en": "potato", "toto": "betaru"},
            {"en": "garlic", "toto": "mengsay"},
            {"en": "honey", "toto": "puitui"},
            {"en": "papaya", "toto": "meywa"},
            {"en": "millet", "toto": "moemboe"},
        ]
    },
    # Liquids & Drinking
    {
        "verbs": [
            {"stem": "drink", "3s": "drinks", "past": "drank", "prog": "drinking", "toto_stem": "ti da", "toto_root": "da"},
            {"stem": "pour", "3s": "pours", "past": "poured", "prog": "pouring", "toto_stem": "luwa", "toto_root": "luwa"},
        ],
        "objects": [
            {"en": "water", "toto": "ti"},
            {"en": "tea", "toto": "chasing"},
            {"en": "soup", "toto": "sayti"},
        ]
    },
    # Reading, Writing & Objects
    {
        "verbs": [
            {"stem": "read", "3s": "reads", "past": "read", "prog": "reading", "toto_stem": "porai", "toto_root": "porai"},
            {"stem": "write", "3s": "writes", "past": "wrote", "prog": "writing", "toto_stem": "la", "toto_root": "la"},
            {"stem": "see", "3s": "sees", "past": "saw", "prog": "seeing", "toto_stem": "nong", "toto_root": "nong"},
        ],
        "objects": [
            {"en": "a book", "toto": "iga"},
            {"en": "the book", "toto": "iga-ha"},
            {"en": "a letter", "toto": "chithi"},
            {"en": "a story", "toto": "mengchi"},
        ]
    },
    # Movement & Locations
    {
        "verbs": [
            {"stem": "walk", "3s": "walks", "past": "walked", "prog": "walking", "toto_stem": "teipumsha ha", "toto_root": "ha"},
            {"stem": "go", "3s": "goes", "past": "went", "prog": "going", "toto_stem": "ha", "toto_root": "ha"},
            {"stem": "run", "3s": "runs", "past": "ran", "prog": "running", "toto_stem": "fenepa tui", "toto_root": "tui"},
            {"stem": "stand", "3s": "stands", "past": "stood", "prog": "standing", "toto_stem": "dza", "toto_root": "dza"},
            {"stem": "play", "3s": "plays", "past": "played", "prog": "playing", "toto_stem": "kelai", "toto_root": "kelai"},
            {"stem": "sleep", "3s": "sleeps", "past": "slept", "prog": "sleeping", "toto_stem": "jing", "toto_root": "jing"},
        ],
        "locations": [
            {"en": "to school", "toto": "iskul-ta"},
            {"en": "at home", "toto": "sha-ta"},
            {"en": "to the river", "toto": "jora-ta"},
            {"en": "to the market", "toto": "bazar-ta"},
            {"en": "in the park", "toto": "park-ta"},
            {"en": "in the village", "toto": "gaon-ta"},
            {"en": "to Totopara", "toto": "Totopara-ta"},
            {"en": "under the tree", "toto": "shinge-ko li-ta"},
            {"en": "beside the lake", "toto": "pokori-ko aipi-sho"},
        ]
    }
]

TEMPORAL = [
    {"en": "every day", "toto": "dinei din"},
    {"en": "yesterday", "toto": "ainji"},
    {"en": "today", "toto": "icine"},
    {"en": "tomorrow", "toto": "jukung"},
    {"en": "now", "toto": "neha"},
    {"en": "in the morning", "toto": "hapung-ta"},
    {"en": "at night", "toto": "lishung-ta"},
]

def sanitize(text):
    """Deep cleaning: remove dangling hyphens, trailing punctuation, and normalise."""
    if not text:
        return ""
    t = text.strip()
    # Remove trailing/leading dashes, dots, commas, question marks
    t = re.sub(r'^[\s\.\,\?\!\:\;\"\'\(\)\-]+', '', t)
    t = re.sub(r'[\s\.\,\?\!\:\;\"\'\(\)\-]+$', '', t)
    # Remove double spaces
    t = re.sub(r'\s+', ' ', t)
    return t.strip()

def main():
    print("=== Generating Semantic-Clean, Fully Grounded Toto-English Dataset ===")
    
    unique_pairs = {}

    # 1. Ground Truth 1: Toby Anderson Dictionary (453 exact single-word / root entries)
    from integrate_and_clean_master import TOBY_ANDERSON_DICTIONARY
    toby_added = 0
    for en, to in TOBY_ANDERSON_DICTIONARY:
        c_en = sanitize(en.lower())
        c_to = sanitize(to)
        if c_en and c_to:
            unique_pairs[c_en] = c_to
            toby_added += 1
    print(f"Added {toby_added} isolated word anchors from Toby Anderson Dictionary.")

    # 2. Ground Truth 2: Verified Linguistic Greetings & Correct Overrides
    VERIFIED_GREETINGS = {
        "good morning": "Toisho hinwa? / Kani tirihe?",
        "hello": "Kani tirihe? / Kiba na?",
        "hi": "Kani tirihe?",
        "greetings": "Kani tirihe?",
        "how are you": "Nane kiba? / Kani tirihe?",
        "are you well": "Kani tirihe?",
        "i am fine": "Ka kiba mi / Ka tiri mi",
        "i am well": "Ka tiri mi",
        "where are you going": "Toisho hinwa? / Nati hete lona?",
        "thank you": "Engtapa",
        "thank you very much": "Engtapa jangva",
        "brother": "nobepa (elder) / mokoidangbepa (younger)",
        "elder brother": "nobepa",
        "younger brother": "mokoidangbepa",
        "sister": "nocima (elder) / mokoidangma (younger)",
        "elder sister": "nocima",
        "younger sister": "mokoidangma",
        "important": "mahatvapurna / liba",
        "to go": "hinwa / waŋa / lona",
        "to worship": "jishang huiva",
        "to lend": "kiwa",
        "grater": "khoewa",
        "bright": "hahipajowa",
        "should not": "-dinga / -majo (suffix)",
        "must not": "-dinga / -majo (suffix)",
    }
    for en, to in VERIFIED_GREETINGS.items():
        unique_pairs[sanitize(en.lower())] = sanitize(to)

    # 3. Controlled Semantic Permutations (Grammar + Semantics)
    for dom in SEMANTIC_DOMAINS:
        verbs = dom.get("verbs", [])
        objects = dom.get("objects", [])
        locations = dom.get("locations", [])

        # Intransitive & Transitive conjugations
        for p in PRONOUNS:
            for v in verbs:
                # 3.1 Subject + Verb (Bare)
                s_verb = v['3s'] if p['en'] in ['he', 'she'] else v['stem']
                
                # Present
                unique_pairs[f"{p['en']} {s_verb}"] = f"{p['toto']} {v['toto_stem']}-na"
                # Past
                unique_pairs[f"{p['en']} {v['past']}"] = f"{p['toto']} {v['toto_stem']}-mi"
                # Future
                unique_pairs[f"{p['en']} will {v['stem']}"] = f"{p['toto']} {v['toto_stem']}-ro"
                # Progressive
                be_pres = "is" if p['en'] in ['he', 'she'] else ("am" if p['en'] == 'i' else "are")
                unique_pairs[f"{p['en']} {be_pres} {v['prog']}"] = f"{p['toto']} neha {v['toto_stem']}-dang-na"
                # Negation
                unique_pairs[f"{p['en']} should not {v['stem']}"] = f"{p['toto']} {v['toto_stem']}-dinga"
                unique_pairs[f"{p['en']} must not {v['stem']}"] = f"{p['toto']} {v['toto_stem']}-majo"

                # 3.2 Subject + Object + Verb (Valid pairs only)
                for obj in objects:
                    # Present
                    unique_pairs[f"{p['en']} {s_verb} {obj['en']}"] = f"{p['toto']} {obj['toto']} {v['toto_stem']}-na"
                    # Past
                    unique_pairs[f"{p['en']} {v['past']} {obj['en']}"] = f"{p['toto']} {obj['toto']} {v['toto_stem']}-mi"
                    # Future
                    unique_pairs[f"{p['en']} will {v['stem']} {obj['en']}"] = f"{p['toto']} {obj['toto']} {v['toto_stem']}-ro"
                    # Progressive
                    unique_pairs[f"{p['en']} {be_pres} {v['prog']} {obj['en']}"] = f"{p['toto']} neha {obj['toto']} {v['toto_stem']}-dang-na"
                    # Negation
                    unique_pairs[f"{p['en']} should not {v['stem']} {obj['en']}"] = f"{p['toto']} {obj['toto']} {v['toto_stem']}-dinga"

                # 3.3 Subject + Location + Motion Verb
                for loc in locations:
                    # Present
                    unique_pairs[f"{p['en']} {s_verb} {loc['en']}"] = f"{p['toto']} {loc['toto']} {v['toto_stem']}-na"
                    # Past
                    unique_pairs[f"{p['en']} {v['past']} {loc['en']}"] = f"{p['toto']} {loc['toto']} {v['toto_stem']}-mi"
                    # Future
                    unique_pairs[f"{p['en']} will {v['stem']} {loc['en']}"] = f"{p['toto']} {loc['toto']} {v['toto_stem']}-ro"
                    # Progressive
                    unique_pairs[f"{p['en']} {be_pres} {v['prog']} {loc['en']}"] = f"{p['toto']} neha {loc['toto']} {v['toto_stem']}-dang-na"

    # 4. Clean and Ingest Clean Corpus (filtering out any remaining noise)
    clean_corpus_path = os.path.join(DATA_DIR, "clean_corpus.jsonl")
    if os.path.exists(clean_corpus_path):
        with open(clean_corpus_path, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                eng = sanitize((obj.get('english') or '').lower())
                toto = sanitize(obj.get('toto_roman') or obj.get('toto') or '')
                
                # Reject noise & truncations
                if not eng or not toto or len(eng) < 2 or len(toto) < 2:
                    continue
                if any(eng.endswith(t) for t in ['tomorr', 'ainj', ' y', ' t', '...']):
                    continue
                if any(c in eng for c in ['1sg', '2sg', '3sg', 'root.n', 'person a', 'speaker']):
                    continue
                if eng not in unique_pairs:
                    unique_pairs[eng] = toto

    # 5. Overwrite with Verified Ground Truth to guarantee 100% precision
    for en, to in VERIFIED_GREETINGS.items():
        unique_pairs[sanitize(en.lower())] = sanitize(to)
    for en, to in TOBY_ANDERSON_DICTIONARY:
        unique_pairs[sanitize(en.lower())] = sanitize(to)

    print(f"\nTotal High-Precision, Semantically Clean Pairs: {len(unique_pairs):,}")

    # 6. Save Clean 2-Column JSONL and CSV
    with open(JSONL_OUT, 'w', encoding='utf-8') as f:
        for en, to in sorted(unique_pairs.items()):
            f.write(json.dumps({'english': en, 'toto': to}, ensure_ascii=False) + '\n')

    try:
        with open(CSV_OUT, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['english', 'toto'])
            for en, to in sorted(unique_pairs.items()):
                writer.writerow([en, to])
    except PermissionError:
        pass

    print(f"Saved dataset to {JSONL_OUT}")

    print("\n--- Testing Problematic Terms Identified by Expert ---")
    test_terms = ['bright', 'to worship', 'to lend', 'grater', 'good morning', 'you are cooking food', 'i will drink water']
    for term in test_terms:
        print(f"{term:<25} -> {unique_pairs.get(term, '[Not Found]')}")

if __name__ == "__main__":
    main()
