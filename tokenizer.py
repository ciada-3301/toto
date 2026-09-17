import sys
import os
import json
import warnings
from abc import ABC, abstractmethod

sys.stdout.reconfigure(encoding='utf-8')

PAD_IDX, UNK_IDX, BOS_IDX, EOS_IDX = 0, 1, 2, 3
PAD_TOKEN, UNK_TOKEN, BOS_TOKEN, EOS_TOKEN = '<pad>', '<unk>', '<bos>', '<eos>'

class BaseTokenizer(ABC):
    @abstractmethod
    def train(self, corpus_texts):
        pass
        
    @abstractmethod
    def encode(self, text, add_bos=True, add_eos=True):
        pass
        
    @abstractmethod
    def decode(self, ids):
        pass

    @property
    @abstractmethod
    def vocab_size(self):
        pass
        
    @abstractmethod
    def save(self, path):
        pass

    @abstractmethod
    def load(self, path):
        pass


class CharacterTokenizer(BaseTokenizer):
    def __init__(self):
        self.char2id = {PAD_TOKEN: PAD_IDX, UNK_TOKEN: UNK_IDX, BOS_TOKEN: BOS_IDX, EOS_TOKEN: EOS_IDX}
        self.id2char = {PAD_IDX: PAD_TOKEN, UNK_IDX: UNK_TOKEN, BOS_IDX: BOS_TOKEN, EOS_IDX: EOS_TOKEN}

    def train(self, corpus_texts):
        for text in corpus_texts:
            for char in text:
                if char not in self.char2id:
                    idx = len(self.char2id)
                    self.char2id[char] = idx
                    self.id2char[idx] = char

    def encode(self, text, add_bos=True, add_eos=True):
        ids = []
        if add_bos:
            ids.append(BOS_IDX)
        ids.extend([self.char2id.get(c, UNK_IDX) for c in text])
        if add_eos:
            ids.append(EOS_IDX)
        return ids

    def decode(self, ids):
        chars = []
        for i in ids:
            if i in (PAD_IDX, BOS_IDX, EOS_IDX):
                continue
            if i == UNK_IDX:
                chars.append(UNK_TOKEN)
            else:
                chars.append(self.id2char.get(i, UNK_TOKEN))
        return "".join(chars).replace(UNK_TOKEN, "?")

    @property
    def vocab_size(self):
        return len(self.char2id)

    def save(self, path):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'char2id': self.char2id}, f, ensure_ascii=False)

    def load(self, path):
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.char2id = data['char2id']
            self.id2char = {int(v): k for k, v in self.char2id.items()}

class SubwordTokenizer(BaseTokenizer):
    def __init__(self, vocab_size=2000, model_prefix='sp_model'):
        self.vocab_size_target = vocab_size
        self.model_prefix = model_prefix
        self.sp = None
        try:
            import sentencepiece as spm
            self.spm = spm
        except ImportError:
            self.spm = None
            warnings.warn("SentencePiece not installed. SubwordTokenizer will fail unless installed.")

    def train(self, corpus_texts):
        if not self.spm:
            raise ImportError("SentencePiece not installed.")
        
        # Write temporary corpus
        temp_file = self.model_prefix + "_temp.txt"
        with open(temp_file, 'w', encoding='utf-8') as f:
            for text in corpus_texts:
                f.write(text + "\n")
        
        self.spm.SentencePieceTrainer.train(
            input=temp_file,
            model_prefix=self.model_prefix,
            vocab_size=self.vocab_size_target,
            pad_id=PAD_IDX,
            unk_id=UNK_IDX,
            bos_id=BOS_IDX,
            eos_id=EOS_IDX,
            pad_piece=PAD_TOKEN,
            unk_piece=UNK_TOKEN,
            bos_piece=BOS_TOKEN,
            eos_piece=EOS_TOKEN,
            character_coverage=0.9995
        )
        if os.path.exists(temp_file):
            os.remove(temp_file)
        self.sp = self.spm.SentencePieceProcessor()
        self.sp.load(f"{self.model_prefix}.model")

    def encode(self, text, add_bos=True, add_eos=True):
        if not self.sp:
            raise RuntimeError("SentencePiece model not loaded.")
        ids = self.sp.encode_as_ids(text)
        if add_bos:
            ids = [BOS_IDX] + ids
        if add_eos:
            ids = ids + [EOS_IDX]
        return ids

    def decode(self, ids):
        if not self.sp:
            raise RuntimeError("SentencePiece model not loaded.")
        return self.sp.decode_ids([i for i in ids if i not in (PAD_IDX, BOS_IDX, EOS_IDX)])

    @property
    def vocab_size(self):
        if self.sp:
            return self.sp.get_piece_size()
        return self.vocab_size_target

    def save(self, path):
        pass # SentencePiece saves itself via prefix during train. We just load.

    def load(self, path):
        if not self.spm:
            raise ImportError("SentencePiece not installed.")
        self.sp = self.spm.SentencePieceProcessor()
        self.sp.load(path)


def create_tokenizer(tokenizer_type='char', **kwargs):
    if tokenizer_type == 'subword':
        try:
            import sentencepiece as spm
            return SubwordTokenizer(**kwargs)
        except ImportError:
            warnings.warn("SentencePiece not available, falling back to CharacterTokenizer")
            return CharacterTokenizer()
    else:
        return CharacterTokenizer()
