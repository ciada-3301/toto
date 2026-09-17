/**
 * Toto Script (Unicode 14.0, U+1E290 - U+1E2BF) Transliteration Module.
 * Developed by Padma Shri Dhaniram Toto (2015), encoded into Unicode 14.0 (Sept 2021).
 */

const LOOKUP: Record<string, string> = {
  // Digraphs (3-letter & 2-letter)
  "iuh": "\u{1E2A4}",
  "eoh": "\u{1E2A9}",
  "aeh": "\u{1E2AC}",
  "ih": "\u{1E2A2}",
  "eh": "\u{1E2A7}",
  "ng": "\u{1E298}",
  "ŋ": "\u{1E298}",
  "ch": "\u{1E29A}",
  "ae": "\u{1E2AB}",
  "ɛ": "\u{1E2AB}",
  "eo": "\u{1E2A8}",
  "ə": "\u{1E2A8}",
  "ɔ": "\u{1E2A8}",
  "iu": "\u{1E2A3}",
  "ʉ": "\u{1E2A3}",
  // Consonants
  "p": "\u{1E290}",
  "b": "\u{1E291}",
  "t": "\u{1E292}",
  "d": "\u{1E293}",
  "k": "\u{1E294}",
  "g": "\u{1E295}",
  "m": "\u{1E296}",
  "n": "\u{1E297}",
  "s": "\u{1E299}",
  "c": "\u{1E29A}",
  "y": "\u{1E29B}",
  "w": "\u{1E29C}",
  "j": "\u{1E29D}",
  "h": "\u{1E29E}",
  "r": "\u{1E29F}",
  "l": "\u{1E2A0}",
  // Single Vowels
  "i": "\u{1E2A1}",
  "u": "\u{1E2A5}",
  "e": "\u{1E2A6}",
  "o": "\u{1E2AA}",
  "a": "\u{1E2AD}"
};

/**
 * Transliterate Romanized Toto to authentic Toto Script (Unicode 14.0).
 */
export function romanToToto(romanText: string): string {
  if (!romanText) return "";

  const result: string[] = [];
  let i = 0;
  const length = romanText.length;

  while (i < length) {
    const tri = romanText.substring(i, i + 3).toLowerCase();
    const bi = romanText.substring(i, i + 2).toLowerCase();
    const single = romanText.substring(i, i + 1).toLowerCase();

    if (i + 3 <= length && LOOKUP[tri]) {
      result.push(LOOKUP[tri]);
      i += 3;
    } else if (i + 2 <= length && LOOKUP[bi]) {
      result.push(LOOKUP[bi]);
      i += 2;
    } else if (LOOKUP[single]) {
      result.push(LOOKUP[single]);
      i += 1;
    } else {
      result.push(romanText[i]);
      i += 1;
    }
  }

  return result.join("");
}
