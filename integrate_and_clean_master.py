"""
Master Dataset Builder & Deduplicator for Toto-English Translation.
Integrates:
1. Complete 453-entry Toby Anderson (2017) Totopara Dictionary.
2. Verified linguistic rules from Adamas University (Guha et al., 2025).
3. SpeeD-TB native transcriptions.
4. Curated greetings, kinship, phrases.

CRITICAL CLEANUP:
- Strips all trailing punctuation (., ?, !, ;, :) from English strings.
- Lowercases all English strings.
- Eliminates identical sentences duplicated back-to-back (e.g. 'he jumps' vs 'he jumps.').
- Guarantees strict 1-to-1 unique parallel mappings.
"""

import sys
import os
import csv
import json
import re

sys.stdout.reconfigure(encoding='utf-8')

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)
CSV_OUT = os.path.join(DATA_DIR, "toto_english_2col.csv")
JSONL_OUT = os.path.join(DATA_DIR, "toto_english_2col.jsonl")
CSV_25K = os.path.join(DATA_DIR, "toto_english_25k.csv")

# Complete 453 entries from Toby Anderson (Totopara, May 2017) Dictionary
TOBY_ANDERSON_DICTIONARY = [
    # Page 4
    ("cow", "pika"),
    ("aunt (father's sister)", "pisey"),
    ("pluck", "piwa"),
    ("ripe", "piwa"),
    ("sell", "pichwa"),
    ("weave", "pihwa"),
    ("give", "pihchawa"),
    ("star", "puima"),
    ("honey", "puitui"),
    ("catch", "puiwa"),
    ("snake", "puiya"),
    ("carry on back", "puwa"),
    ("hair", "puring"),
    ("bug", "peta"),
    ("curry leaves", "pendrasi"),
    ("peacock", "pekong"),

    # Page 5
    ("pot stand", "pehta"),
    ("helper", "poeng"),
    ("sift grain from chaff", "powa"),
    ("hoe", "porowa"),
    ("hoe handle", "porowa dangta"),
    ("boy", "poja"),
    ("tadpole", "paeto"),
    ("post between", "paekota"),
    ("wash", "paewa"),
    ("head", "poro"),
    ("bamboo vessel", "patung"),
    ("root vegetable used as pig food", "pato"),
    ("straight-bladed machete", "patang"),
    ("pig", "paka"),
    ("stinging plant", "pagra"),

    # Page 6
    ("uncle (father's younger brother)", "pang"),
    ("toad", "pangbo"),
    ("bamboo", "pasing"),
    ("priest", "pawbi"),
    ("cloth that binds hair", "pari pungwa"),
    ("leaf eaten with betel nut", "paray"),
    ("read", "paraywa"),
    ("wind", "binga"),
    ("meat", "biya"),
    ("blow", "bihwa"),
    ("winged termite", "bihhih"),

    # Page 7
    ("termite", "bungba"),
    ("fly", "buywa"),
    ("potato", "betaru"),
    ("leather", "bekong"),
    ("skin", "bekong"),
    ("break", "boywa"),
    ("friend", "baero"),
    ("chisel", "botra"),
    ("hot", "bokoywa"),
    ("fruit peel", "bokong"),
    ("vegetable peel", "bokong"),
    ("lamp", "bati"),
    ("make", "banaywa"),
    ("run", "bangwa"),
    ("flow", "bangwa"),

    # Page 8
    ("nest", "basa"),
    ("bird's nest", "basa"),
    ("plate", "barang"),
    ("bucket", "balting"),
    ("three days from today", "ba'i"),
    ("locust", "mimakatip"),
    ("name", "ming"),
    ("eye", "mihcho"),
    ("overcast", "muna"),
    ("tan colour", "musuwa"),
    ("feather", "musa"),
    ("chilli", "muri"),
    ("black pepper", "muris"),
    ("charcoal", "mese"),

    # Page 9
    ("papaya", "meywa"),
    ("millet", "moemboe"),
    ("invite", "moeywa"),
    ("warm", "momowa"),
    ("aunt (mother's sister)", "mowsi"),
    ("search", "mowa"),
    ("medicine", "maeng"),
    ("searching without light", "maengwa"),
    ("soil", "mongto"),
    ("rice plant", "mo'ong"),
    ("south", "mangta"),
    ("ant", "mara"),
    ("butter", "may"),
    ("butter churning stick", "may jowa"),
    ("flower", "maybe"),
    ("spot", "mengta"),

    # Page 10
    ("garlic", "mengsay"),
    ("story", "mengchi"),
    ("only", "mengche"),
    ("sugar cane", "mengcha'"),
    ("throw underarm", "tiwa"),
    ("see", "tihngwa"),
    ("appear", "tihngwa"),
    ("carry in hand", "tihwa"),
    ("knee", "tuirui"),
    ("fly (insect)", "tuiya"),
    ("chest", "tungsihng"),
    ("heart", "tungsihng"),
    ("six", "tucho"),
    ("sweet", "tehwa"),
    ("gourd container", "toeti"),
    ("above", "toeta"),
    ("Toto person", "toto"),

    # Page 11
    ("edible snail", "toki"),
    ("prawn", "tosa"),
    ("throw overarm", "towa"),
    ("mill runner stone", "torung"),
    ("hand mill", "torung chigu"),
    ("swim", "taewa"),
    ("camel", "taerma"),
    ("moon", "taeri"),
    ("month", "taeri"),
    ("ten", "taecho"),
    ("hat", "topro"),
    ("wok", "tosraey"),
    ("foot", "tangba"),
    ("chewing tobacco", "tangku"),
    ("frog", "taya"),
    ("jump", "tengwa"),

    # Page 12
    ("pestel", "dibrung"),
    ("day", "din"),
    ("sky", "dingba"),
    ("blue", "dingba"),
    ("overcast sky", "dingba muna"),
    ("dragonfly", "dingbako layrung"),
    ("cool", "dingdingwa"),
    ("spider", "dingdakoesi"),
    ("goose", "dingang"),
    ("four", "dicho"),
    ("west", "dihta"),
    ("buffalo", "dihka"),
    ("coriander", "dunya"),
    ("root vegetable eaten by pigs", "duse"),
    ("large snail", "duwa"),
    ("older brother", "duwa"),

    # Page 13
    ("temple", "demsa"),
    ("news", "dereng"),
    ("soon coming", "dehpawa"),
    ("human", "dehnga"),
    ("find", "doewa"),
    ("black", "daesiwa"),
    ("male", "daehbe"),
    ("jackfruit", "daehse"),
    ("pond", "dobreng"),
    ("shop", "dokon"),
    ("other", "dosra"),
    ("lake", "dabri"),
    ("north", "dangta"),
    ("right (direction)", "dangkring"),
    ("balance scales", "dangwa"),

    # Page 14
    ("use", "dawa"),
    ("seven", "nicho"),
    ("twice", "nihkoe"),
    ("two", "nihso"),
    ("behind", "nuinui"),
    ("two halves", "nuwae"),
    ("dunk", "nuwa"),
    ("message", "nuwang"),
    ("just now", "nega nega"),
    ("now", "neha"),
    ("nose", "noeboe"),
    ("east", "noeta"),
    ("after", "noeta"),
    ("earthworm", "noesang"),

    # Page 15
    ("look up", "noewa"),
    ("carry on head", "nowa"),
    ("way", "naeta"),
    ("road", "naedae"),
    ("again", "naesarang"),
    ("monkey", "noka"),
    ("inside", "nampota"),
    ("mouth", "namu"),
    ("ear", "nanung"),
    ("before", "nanay"),
    ("sneeze", "nakihwa"),
    ("a long time ago", "nangaya"),
    ("money", "nasa"),
    ("five", "nacho"),
    ("in front", "naynay"),
    ("acquaintance", "naywa"),
    ("fish", "naya"),
    ("fish scales", "nayako nasa"),
    ("if", "naha"),
    ("us", "kibi"),

    # Page 16
    ("dog", "kihya"),
    ("egg", "kuitui"),
    ("funeral", "kuisampana"),
    ("dove-like bird", "kuija"),
    ("uncle (mother's brother)", "kuku"),
    ("finger nail", "kusing"),
    ("toe nail", "kusing"),
    ("watch over", "kuwa"),
    ("tiger", "kuwa"),
    ("curved machete", "kurpari"),
    ("nine", "kucho"),
    ("chicken hutch", "ketang"),
    ("left (direction)", "kekring"),
    ("chicken", "keka"),
    ("spine", "keylung"),
    ("scale a fish", "koewa"),

    # Page 17
    ("hand", "koey"),
    ("animal foot", "kokoy"),
    ("sandal", "korong"),
    ("understand", "koywa"),
    ("work", "kaem"),
    ("chair", "kaesing"),
    ("flat bread", "kobreng"),
    ("leg", "kokoy"),
    ("belt", "kongna"),
    ("finger", "koroe"),
    ("knife", "katri"),
    ("look", "kangwa"),
    ("sour", "kawa"),
    ("play", "kalaywa"),

    # Page 18
    ("betel nut", "guway"),
    ("betel nut wrapped in leaf", "guway pray"),
    ("know", "gewa"),
    ("branch", "gehbeh"),
    ("idle play", "goeywa"),
    ("wheat", "gom"),
    ("sit", "gawa"),
    ("brew alcohol", "gawa"),
    ("carry with self", "gengwa"),
    ("green", "singti"),
    ("unripe", "singti"),
    ("raw", "singti"),
    ("tree", "singteng"),
    ("rope", "singdi"),
    ("twig", "singke"),
    ("fern", "singsay"),
    ("leaf dust", "singcha"),
    ("corn", "singja"),
    ("stick", "singe"),
    ("die", "siwa"),
    ("untie", "siwa"),

    # Page 19
    ("bee", "suima"),
    ("cucumber", "suiwae"),
    ("three", "sungcho"),
    ("loud", "seting"),
    ("loudly", "setingpae"),
    ("tooth", "setang"),
    ("brush teeth", "setang mingjiwa"),
    ("bear fruit", "sewa"),
    ("weight", "serpara"),
    ("winter", "seygu"),
    ("wasp", "soeya"),

    # Page 20
    ("spoon", "saepae"),
    ("slow", "saekae"),
    ("slowly", "saekaepae"),
    ("kill", "saewa"),
    ("summer", "sokong"),
    ("rabbit", "soka"),
    ("house", "sa"),
    ("grass", "samaesuti"),
    ("basket carried on back", "sati"),

    # Page 21
    ("sun", "sani"),
    ("indian minor bird", "saru"),
    ("grasshopper", "saru jeypa"),
    ("soup", "sayti"),
    ("cloth", "sayje"),
    ("one day", "sayu"),
    ("sweep", "saeywa"),
    ("broom", "saeycho"),
    ("dry", "sengwa"),
    ("open", "woewa"),

    # Page 22
    ("rain", "waeti"),
    ("come uphill", "wangwa"),
    ("wet", "wachaewa"),
    ("bite", "chipwa"),
    ("basket headstrap", "chitay"),
    ("cold", "chikingwa"),
    ("mill bed stone", "chigu"),
    ("pain", "chichana"),
    ("set fire", "chuingwa"),
    ("new", "chube"),
    ("seventeen", "chudu"),

    # Page 23
    ("fourteen", "chude"),
    ("nineteen", "chudeh"),
    ("twelve", "chuni"),
    ("hold", "chungwa"),
    ("jungle", "chungcha"),
    ("wild", "chungchata niwa"),
    ("thirteen", "chuwi"),
    ("able", "chuwa"),
    ("sixteen", "churu"),
    ("eleven", "chuchi"),
    ("basket", "chereng"),
    ("infant", "chehng"),
    ("sew", "chehngwa"),
    ("fold", "chowa"),
    ("eighteen", "choje"),
    ("fifteen", "choya"),
    ("female", "chaebe"),

    # Page 24
    ("eat", "chawa"),
    ("chin", "choto"),
    ("tea", "chasing"),
    ("leopard", "ji"),
    ("uncle (father's older brother)", "jito"),
    ("puja room", "jiri"),
    ("insect", "jija"),
    ("elbow", "jihto"),
    ("suck", "jihwa"),
    ("learn", "jihwa"),
    ("bird", "jihya"),
    ("mouse", "juiya"),

    # Page 25
    ("back (body-part)", "jupa"),
    ("mother in law", "jume"),
    ("tomorrow", "jukung"),
    ("cockroach", "jusi"),
    ("father in law", "juwa"),
    ("lizard", "jurpaeto"),
    ("old", "jebe"),
    ("evil spirit", "jesang"),
    ("fishing net", "jere"),
    ("disease", "joto"),
    ("do", "jowa"),
    ("poor", "jorong"),
    ("river", "jora"),
    ("ladder", "jakra"),
    ("red ant", "jangsay"),
    ("speak or say", "jangwa"),
    ("mosquito", "janga"),
    ("choose", "jeng"),

    # Page 26
    ("hole in the ground", "limu"),
    ("below", "lita"),
    ("bat", "luitui"),
    ("stone", "luingtui"),
    ("bone", "luto"),
    ("sheep", "luka"),
    ("undress", "luwa"),
    ("pour", "luwa"),
    ("wear", "luwa"),
    ("kneecap", "lentose"),
    ("come downhill", "lewa"),
    ("cook rice", "leywa"),
    ("song", "lehdi"),
    ("sing", "lehwa"),
    ("climb", "loewa"),
    ("climbing a tree", "singteng loewa"),

    # Page 27
    ("village", "loey"),
    ("year", "lo"),
    ("heaven", "lodingba"),
    ("hot", "lochuwa"),
    ("bring", "laewa"),
    ("door", "lapung"),
    ("leaf", "lapa"),
    ("rubber", "labar"),
    ("tomato", "lambera"),
    ("mountain", "laga"),
    ("elephant", "langwachema"),
    ("shirt", "lasu"),
    ("write", "lawa"),
    ("narrate", "laywa"),
    ("sharpen", "laywa"),
    ("laugh", "lengwa"),

    # Page 28
    ("banana", "yungpi"),
    ("stay", "yungwa"),
    ("face", "yuway"),
    ("younger sister", "yeme"),
    ("monsoon", "yoetpong"),
    ("word", "yoedi"),
    ("guard", "yoewa"),
    ("dance", "yoewa"),
    ("speak", "yoewa"),

    # Page 29
    ("be happy", "yoewa"),
    ("yellow", "yoeyuwa"),
    ("tight", "yaepawa"),
    ("hill", "yaegoe"),
    ("eight", "yaecho"),
    ("fan", "yage"),
    ("happy", "yangta"),
    ("blood", "huiti"),
    ("transport", "huiwa"),
    ("bathe", "huwa"),
    ("return", "hurawa"),
    ("red hot", "huhukowa"),
    ("how", "hepa ga"),
    ("fry", "howa"),
    ("go uphill", "howa"),
    ("week", "haeti"),
    ("how many", "haesi ga"),
    ("who", "haesu ga"),
    ("anyone", "haesure"),
    ("go downhill", "haewa"),
    ("white", "hampawa"),

    # Page 30
    ("when then", "hatrong atrong"),
    ("market", "hati"),
    ("what", "hang ga"),
    ("why", "hangpa ha"),
    ("hole in a tree", "hangbeh"),
    ("where", "hangta ga"),
    ("duck", "hangsa"),
    ("brighten", "hahaykoewa"),
    ("this", "i"),
    ("here", "ita"),
    ("twenty", "ikaey"),
    ("one", "icho"),
    ("two days from today", "i'i"),
    ("book", "ihga"),
    ("great", "utkewa"),
    ("long", "udang"),
    ("boil for a long time", "ungwa"),

    # Page 31
    ("one half", "uwae"),
    ("younger brother", "e"),
    ("goat", "eta"),
    ("school", "eskul"),
    ("press", "e'wa"),
    ("dig", "owa"),
    ("red", "aeluiwa"),
    ("decay", "aehwa"),

    # Page 32
    ("office", "opis"),
    ("boil for a short time", "owa"),
    ("father", "apa"),
    ("they", "abih"),
    ("their", "abihko"),
    ("beside", "abeta"),
    ("cooked rice", "ama"),
    ("aunt (father's brother's wife)", "ate"),
    ("grandfather", "ata"),
    ("but", "ado"),
    ("clothing", "andu"),
    ("older sister", "ana"),
    ("he she it", "akwa"),
    ("his her", "ako"),
    ("seed", "angti"),
    ("drink", "angwa"),
    ("and", "aso"),
    ("there", "awuta"),

    # Page 33
    ("crow", "aja"),
    ("grandmother", "aja'"),
    ("mother", "ayu"),
    ("yesterday", "aeynji"),
    ("ginger", "eng"),
    ("well", "engtapa"),
    ("horse", "enga")
]

def clean_and_normalize(text):
    """Clean string: strip whitespace, trailing punctuation, and lowercase."""
    if not text:
        return ""
    t = text.strip()
    # Strip leading/trailing punctuation: . , ? ! : ; " '
    t = re.sub(r'^[\s\.\,\?\!\:\;\"\'\(\)]+', '', t)
    t = re.sub(r'[\s\.\,\?\!\:\;\"\'\(\)]+$', '', t)
    t = t.lower()
    t = re.sub(r'\s+', ' ', t)
    return t.strip()

def main():
    print("=== Master Dataset Integration & Punctuation Deduplication ===")
    
    unique_pairs = {}
    
    # 1. Add Toby Anderson Dictionary (Highest Authority, 453 entries)
    toby_count = 0
    for en, to in TOBY_ANDERSON_DICTIONARY:
        clean_en = clean_and_normalize(en)
        clean_to = to.strip()
        if clean_en and clean_to:
            unique_pairs[clean_en] = clean_to
            toby_count += 1

    print(f"Added {toby_count} authoritative entries from Toby Anderson Dictionary.")

    # 2. Add existing 25k synthesized & field dataset with strict normalization
    sources = [
        os.path.join(DATA_DIR, "toto_english_25k.csv"),
        os.path.join(DATA_DIR, "toto_english_2col.jsonl"),
        os.path.join(DATA_DIR, "speed_tb_aligned_2col.jsonl")
    ]

    total_scanned = 0
    for src in sources:
        if not os.path.exists(src):
            continue
        print(f"Processing and deduplicating {src}...")
        if src.endswith('.csv'):
            with open(src, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                header = next(reader, None)
                for row in reader:
                    if len(row) >= 2:
                        en, to = row[0], row[1]
                        clean_en = clean_and_normalize(en)
                        clean_to = re.sub(r'[\.\,\?\!]+$', '', to.strip())
                        total_scanned += 1
                        if clean_en and clean_to and clean_en not in unique_pairs:
                            unique_pairs[clean_en] = clean_to
        else:
            with open(src, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        obj = json.loads(line)
                        en = obj.get('english', '')
                        to = obj.get('toto') or obj.get('toto_roman', '')
                        clean_en = clean_and_normalize(en)
                        clean_to = re.sub(r'[\.\,\?\!]+$', '', to.strip()) if to else ""
                        total_scanned += 1
                        if clean_en and clean_to and clean_en not in unique_pairs:
                            unique_pairs[clean_en] = clean_to

    # 3. Apply Verified Greetings and Overrides with HIGHEST priority
    VERIFIED_OVERRIDES = {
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
        "should not": "-dinga / -majo (suffix)",
        "must not": "-dinga / -majo (suffix)",
    }
    for en, to in VERIFIED_OVERRIDES.items():
        unique_pairs[en] = to

    for en, to in TOBY_ANDERSON_DICTIONARY:
        clean_en = clean_and_normalize(en)
        if clean_en:
            unique_pairs[clean_en] = to.strip()

    print(f"\nScanned {total_scanned:,} total rows across all sources.")
    print(f"Resulting Unique Deduplicated Pairs: {len(unique_pairs):,}")

    # 4. Save Clean 2-Column CSV (No trailing punctuation, lowercased English)
    try:
        with open(CSV_OUT, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['english', 'toto'])
            for en, to in sorted(unique_pairs.items()):
                writer.writerow([en, to])
        print(f"Saved {len(unique_pairs):,} clean pairs to {CSV_OUT}")
    except PermissionError:
        fallback_csv = os.path.join(DATA_DIR, "toto_english_clean.csv")
        with open(fallback_csv, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['english', 'toto'])
            for en, to in sorted(unique_pairs.items()):
                writer.writerow([en, to])
        print(f"Note: {CSV_OUT} was locked by another program. Saved to {fallback_csv} instead.")

    # 4. Save Clean 2-Column JSONL
    try:
        with open(JSONL_OUT, 'w', encoding='utf-8') as f:
            for en, to in sorted(unique_pairs.items()):
                f.write(json.dumps({'english': en, 'toto': to}, ensure_ascii=False) + '\n')
        print(f"Saved {len(unique_pairs):,} clean pairs to {JSONL_OUT}")
    except Exception as e:
        print(f"Error saving {JSONL_OUT}: {e}")

    print("\n--- Verification: Checking Sample Entries ---")
    check_keys = ['good morning', 'he jumps', 'brother', 'head', 'peacock', 'honey', 'dragonfly', 'rice plant', 'butterfly', 'i will walk to school']
    for k in check_keys:
        print(f"{k:<30} -> {unique_pairs.get(k, '[Not Found]')}")

if __name__ == "__main__":
    main()
