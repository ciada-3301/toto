import os
import sys
import glob
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8')

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)
JSONL_OUTPUT = os.path.join(DATA_DIR, "clean_corpus.jsonl")

def is_bengali(text):
    if not text:
        return False
    return any(0x0980 <= ord(c) <= 0x09FF for c in text)

def is_english_or_latin(text):
    if not text:
        return False
    latin_chars = sum(1 for c in text if ('a' <= c.lower() <= 'z'))
    bengali_chars = sum(1 for c in text if 0x0980 <= ord(c) <= 0x09FF)
    return latin_chars > 0 and latin_chars > bengali_chars

def clean_text(text):
    if not text:
        return ""
    text = re.sub(r'[\r\n\t]+', ' ', text)
    text = re.sub(r' +', ' ', text)
    return text.strip()

def identify_columns(headers, data_sample):
    """
    Identify column mappings based on headers and data samples.
    Uses a priority system: exact header keywords > partial matches > data sniffing.
    """
    col_map = {
        'english': None,
        'bengali': None,
        'toto_roman': None,
        'toto_bengali': None,
        'ipa': None
    }

    # Skip columns that are clearly serial numbers or categories
    skip_cols = set()
    for col, header in headers.items():
        h_lower = header.lower().strip()
        # Serial number column
        if h_lower.replace('.', '').isdigit():
            skip_cols.add(col)
            continue
        # Category/section columns
        if any(k in h_lower for k in ['category', 'section', 'type', 'suffix', 'changes', 'denotative',
                                        'connotative', 'meaning', 'analysis', 'grammatical category']):
            skip_cols.add(col)
            continue

    # PASS 1: Exact/high-confidence header matching
    for col, header in headers.items():
        if col in skip_cols:
            continue
        h_lower = header.lower().strip()

        # IPA / transcription — match first to avoid conflicts
        if any(k in h_lower for k in ['ipa', 'transcription', 'phonetic']):
            if col_map['ipa'] is None:
                col_map['ipa'] = col
            continue

        # Exact "english" header
        if h_lower in ('english', 'eng', 'english translation', 'adv in english', 'adv in englsih'):
            if col_map['english'] is None:
                col_map['english'] = col
            continue

        # Roman Toto column: "roman", "in roman script", "roman script"
        # This is high-confidence, so override any earlier generic 'toto' assignment
        if 'roman' in h_lower and 'ipa' not in h_lower:
            # If toto_roman was already set by a generic 'toto' header, demote it
            if col_map['toto_roman'] is not None and col_map['toto_bengali'] is None:
                col_map['toto_bengali'] = col_map['toto_roman']
            col_map['toto_roman'] = col
            continue

        # "toto" header (could be Bengali-script Toto or Roman Toto)
        if 'toto' in h_lower and not any(k in h_lower for k in ['ipa', 'transcription', 'analysis']):
            # Check if the data in this column is Bengali script
            is_ben_script = any(is_bengali(row.get(col, '')) for row in data_sample)
            if is_ben_script:
                if col_map['toto_bengali'] is None:
                    col_map['toto_bengali'] = col
            else:
                if col_map['toto_roman'] is None:
                    col_map['toto_roman'] = col
            continue

        # "bengali" header
        if any(k in h_lower for k in ['bengali', 'বাংলা']):
            # Could be standard Bengali or Toto-in-Bengali
            if 'toto' in h_lower:
                if col_map['toto_bengali'] is None:
                    col_map['toto_bengali'] = col
            else:
                if col_map['bengali'] is None:
                    col_map['bengali'] = col
            continue

    # PASS 2: Weaker matches for English column (adjective, noun, verb, derived word, adverb)
    if col_map['english'] is None:
        for col, header in headers.items():
            if col in skip_cols:
                continue
            # Skip columns already assigned
            if col in col_map.values():
                continue
            h_lower = header.lower().strip()
            if any(k == h_lower for k in ['adjective', 'noun', 'verb', 'adverb', 'derived word']):
                col_map['english'] = col
                break

    # PASS 3: If we still don't have Bengali, sniff data for Bengali-script columns
    if not col_map['bengali']:
        for col in set(c for row in data_sample for c in row.keys()):
            if col in skip_cols or col in [v for v in col_map.values() if v]:
                continue
            if any(is_bengali(row.get(col, '')) for row in data_sample):
                h = headers.get(col, '').lower()
                if 'toto' in h:
                    if col_map['toto_bengali'] is None:
                        col_map['toto_bengali'] = col
                else:
                    col_map['bengali'] = col
                    break

    # PASS 4: If we have exactly one Bengali-content column and no assignment, assign it
    if not col_map['bengali'] and not col_map['toto_bengali']:
        for col in set(c for row in data_sample for c in row.keys()):
            if col in skip_cols or col in [v for v in col_map.values() if v]:
                continue
            if any(is_bengali(row.get(col, '')) for row in data_sample):
                col_map['bengali'] = col
                break

    return col_map

def parse_xlsx_sheets(filepath):
    records = []
    try:
        with zipfile.ZipFile(filepath) as z:
            shared_strings = []
            ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
            if 'xl/sharedStrings.xml' in z.namelist():
                ss_tree = ET.fromstring(z.read('xl/sharedStrings.xml'))
                for si in ss_tree.findall(f'{ns}si'):
                    # Each <si> can have a direct <t> or multiple <r><t> runs
                    texts = []
                    for t_elem in si.iter(f'{ns}t'):
                        if t_elem.text:
                            texts.append(t_elem.text)
                    shared_strings.append(''.join(texts))

            sheet_files = [f for f in z.namelist() if f.startswith('xl/worksheets/sheet')]
            for sf in sheet_files:
                tree = ET.fromstring(z.read(sf))
                sheet_rows = {}
                for c in tree.iter():
                    if c.tag.endswith('}c'):
                        cell_ref = c.attrib.get('r', '')
                        cell_type = c.attrib.get('t', '')
                        
                        m_row = re.search(r'\d+', cell_ref)
                        m_col = re.search(r'[A-Z]+', cell_ref)
                        if not m_row or not m_col:
                            continue
                            
                        row_num = int(m_row.group())
                        col_name = m_col.group()

                        v_elem = c.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v')
                        val = ""
                        if v_elem is not None and v_elem.text:
                            val = v_elem.text
                            if cell_type == 's' and val.isdigit() and int(val) < len(shared_strings):
                                val = shared_strings[int(val)]

                        val = clean_text(val)
                        if val:
                            if row_num not in sheet_rows:
                                sheet_rows[row_num] = {}
                            sheet_rows[row_num][col_name] = val

                if not sheet_rows:
                    continue

                # Scan first 10 rows for the best header row (highest keyword count)
                HEADER_KEYWORDS = ['english', 'bengali', 'toto', 'roman', 'ipa',
                                   'adjective', 'noun', 'verb', 'adverb', 'transcription',
                                   'derived word', 'derivation']
                best_header_row = -1
                best_header_score = 0
                best_headers = {}
                for r_num in sorted(sheet_rows.keys())[:10]:
                    row_data = sheet_rows[r_num]
                    row_vals_lower = [v.lower() for v in row_data.values()]
                    # Count how many distinct keywords appear in this row
                    score = sum(1 for kw in HEADER_KEYWORDS 
                               if any(kw in v for v in row_vals_lower))
                    if score > best_header_score:
                        best_header_score = score
                        best_header_row = r_num
                        best_headers = row_data

                headers = best_headers
                header_row_idx = best_header_row
                
                # If no explicit header row found, fallback to first row
                if header_row_idx == -1 and sheet_rows:
                    header_row_idx = min(sheet_rows.keys())
                    headers = sheet_rows[header_row_idx]

                # Data sample for sniffing column content types
                data_sample = []
                for r_num in sorted(sheet_rows.keys()):
                    if r_num > header_row_idx:
                        data_sample.append(sheet_rows[r_num])
                        if len(data_sample) >= 10:
                            break
                            
                col_map = identify_columns(headers, data_sample)
                
                # Debug: print column mapping for this sheet
                mapped_cols = {k: v for k, v in col_map.items() if v}
                if mapped_cols:
                    print(f"    {os.path.basename(sf)}: header_row={header_row_idx}, mapping={mapped_cols}")
                
                # If we couldn't even find an English column, skip sheet
                if not col_map['english']:
                    continue

                for r_num in sorted(sheet_rows.keys()):
                    if r_num <= header_row_idx:
                        continue
                        
                    row_data = sheet_rows[r_num]
                    
                    # Skip rows that are all empty or just a serial number
                    vals = list(row_data.values())
                    if not vals or (len(vals) == 1 and vals[0].replace('.', '').isdigit()):
                        continue
                        
                    eng_txt = row_data.get(col_map['english']) if col_map['english'] else ""
                    
                    # Skip section headers (often long text across one column or specific keywords)
                    if not eng_txt or len(vals) == 1:
                        continue
                        
                    ben_txt = row_data.get(col_map['bengali']) if col_map['bengali'] else ""
                    toto_ben_txt = row_data.get(col_map['toto_bengali']) if col_map['toto_bengali'] else ""
                    toto_rom_txt = row_data.get(col_map['toto_roman']) if col_map['toto_roman'] else ""
                    ipa_txt = row_data.get(col_map['ipa']) if col_map['ipa'] else ""
                    
                    if not eng_txt or (not ben_txt and not toto_ben_txt and not toto_rom_txt):
                        continue

                    records.append({
                        'english': eng_txt,
                        'toto_roman': toto_rom_txt,
                        'toto_bengali': toto_ben_txt,
                        'bengali': ben_txt,
                        'ipa': ipa_txt,
                        'source': f"{os.path.basename(filepath)}:{os.path.basename(sf)}:row{r_num}"
                    })
    except Exception as e:
        print(f"Error parsing xlsx {filepath}: {e}")
    return records

def parse_docx_files(filepath):
    records = []
    try:
        with zipfile.ZipFile(filepath) as z:
            if 'word/document.xml' not in z.namelist():
                return records
                
            tree = ET.fromstring(z.read('word/document.xml'))
            paragraphs = []
            for p in tree.iter():
                if p.tag.endswith('}p'):
                    txt = ''.join([e.text for e in p.iter() if e.tag.endswith('}t') and e.text])
                    cleaned = clean_text(txt)
                    if cleaned:
                        paragraphs.append(cleaned)
            
            for i in range(len(paragraphs) - 1):
                p1 = paragraphs[i]
                p2 = paragraphs[i+1]
                
                # Skip things that look like grammatical annotations or IPA
                def is_valid_text(t):
                    if not t or len(t) < 2: return False
                    if re.search(r'\b(1SG|2SG|3SG|TEMP|DEM\.PROX|PST|PRS)\b', t): return False
                    if '/' in t or '[' in t: return False
                    if re.match(r'^(Person [A-Z]|Speaker \d+):$', t.strip()): return False
                    if len(t) > 300: return False # likely description
                    return True

                if not is_valid_text(p1) or not is_valid_text(p2):
                    continue
                    
                if is_english_or_latin(p1) and is_bengali(p2):
                    records.append({
                        'english': p1,
                        'toto_roman': "",
                        'toto_bengali': p2,
                        'bengali': "",
                        'ipa': "",
                        'source': f"{os.path.basename(filepath)}:p{i}"
                    })
                elif is_bengali(p1) and is_english_or_latin(p2):
                    records.append({
                        'english': p2,
                        'toto_roman': "",
                        'toto_bengali': p1,
                        'bengali': "",
                        'ipa': "",
                        'source': f"{os.path.basename(filepath)}:p{i}"
                    })
    except Exception as e:
        print(f"Error parsing docx {filepath}: {e}")
    return records

def main():
    all_records = []
    stats = defaultdict(lambda: defaultdict(int))

    excel_files = glob.glob("**/*.xlsx", recursive=True)
    print(f"Processing {len(excel_files)} Excel files...")
    for ef in excel_files:
        if os.path.basename(ef).startswith("~"): continue
        recs = parse_xlsx_sheets(ef)
        if recs:
            print(f"  Extracted {len(recs)} pairs from {ef}")
        all_records.extend(recs)

    docx_files = glob.glob("**/*.docx", recursive=True)
    print(f"\nProcessing {len(docx_files)} Word document files...")
    for df in docx_files:
        if os.path.basename(df).startswith("~") or os.path.basename(df).startswith("PROGRESS"): continue
        recs = parse_docx_files(df)
        if recs:
            print(f"  Extracted {len(recs)} pairs from {df}")
        all_records.extend(recs)

    filtered = []
    seen = set()
    for r in all_records:
        eng = r['english']
        
        # Filtering headers and short text
        if any(h in eng.upper() for h in ['ENGLISH', 'BENGALI', 'SECTION', 'CATEGORY', 'GRAMMATICAL', 'IPA', 'CHANGES', 'DENOTATIVE']):
            continue
            
        if len(eng) < 2:
            continue
            
        # Deduplication key based on English and one Toto variant
        tgt_key = r['toto_roman'] or r['toto_bengali'] or r.get('bengali', '')
        if not tgt_key or len(tgt_key) < 2:
            continue
            
        pair_key = (eng.strip().lower(), tgt_key.strip())
        if pair_key not in seen:
            seen.add(pair_key)
            filtered.append(r)
            
            # Update stats
            src_file = r['source'].split(':')[0]
            stats[src_file]['total'] += 1
            if r['toto_roman']: stats[src_file]['toto_roman'] += 1
            if r['toto_bengali']: stats[src_file]['toto_bengali'] += 1
            if r['bengali']: stats[src_file]['bengali'] += 1
            if r['ipa']: stats[src_file]['ipa'] += 1

    print(f"\nTotal unique valid parallel pairs extracted: {len(filtered)}")
    
    print("\nSummary Report:")
    print(f"{'Filename':<40} {'Total':<6} {'T_Rom':<6} {'T_Ben':<6} {'Ben':<6} {'IPA':<6}")
    print("-" * 70)
    for f, s in sorted(stats.items(), key=lambda x: x[1]['total'], reverse=True):
        print(f"{f[:38]:<40} {s['total']:<6} {s['toto_roman']:<6} {s['toto_bengali']:<6} {s['bengali']:<6} {s['ipa']:<6}")

    with open(JSONL_OUTPUT, "w", encoding="utf-8") as f:
        for r in filtered:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nSaved clean dataset to {JSONL_OUTPUT}")

if __name__ == "__main__":
    main()
