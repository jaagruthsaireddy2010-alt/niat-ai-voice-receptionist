"""
Zero-Latency Local File RAG (in-memory BM25).
Loads all .md / .txt files from business_config/knowledge/ once at startup.
Runs in < 1 ms with zero external API calls or extra dependencies.
"""

import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import List, Tuple

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of", "in",
    "on", "at", "for", "with", "about", "do", "does", "did", "can", "could",
    "would", "should", "have", "has", "had", "i", "me", "my", "you", "your",
    "we", "our", "they", "it", "this", "that", "and", "or", "but", "if", "so",
    "what", "when", "where", "how", "any", "yes", "no", "ok", "okay", "please",
    "hello", "hi", "thanks", "thank", "want", "need", "like", "name",
    "membership", "memberships", "book", "booking", "gym",
}

# Maps common regional-script words to English FAQ tokens so native-language queries hit the right chunk
_MULTILINGUAL_HINTS = {
    # Timings / hours / holidays
    "సమయం": "timings hours open", "టైమింగ్": "timings hours open", "ఎప్పుడు": "timings open", "సెలవు": "holidays open",
    "समय": "timings hours open", "टाइम": "timings hours open", "कब": "timings open", "खुला": "open timings", "छुट्टी": "holidays open",
    "நேரம்": "timings hours open", "எப்போது": "timings open", "திறந்து": "open timings", "விடுமுறை": "holidays open",
    "ಸಮಯ": "timings hours open", "ಯಾವಾಗ": "timings open", "ತೆರೆದಿರುತ್ತದೆ": "open timings", "ರಜೆ": "holidays open",
    "वेळ": "timings hours open", "कधी": "timings open", "उघडे": "open timings", "सुट्टी": "holidays open",
    "সময়": "timings hours open", "কখন": "timings open", "খোলা": "open timings", "ছুটি": "holidays open",

    # Parking / location / address
    "పార్కింగ్": "parking location", "అడ్రస్": "location address", "ఎక్కడ": "location address",
    "पार्किंग": "parking location", "पता": "location address", "कहां": "location address", "कहाँ": "location address",
    "பார்க்கிங்": "parking location", "முகவரி": "location address", "எங்கே": "location address",
    "ಪಾರ್ಕಿಂಗ್": "parking location", "ವಿಳಾಸ": "location address", "ಎಲ್ಲಿ": "location address",
    "पत्ता": "location address", "कुठे": "location address",
    "পার্কিং": "parking location", "ঠিকানা": "location address", "কোথায়": "location address",

    # Free trial / demo
    "ట్రయల్": "trial demo free", "డెమో": "trial demo free", "ఫ్రీ": "free trial",
    "ट्रायल": "trial demo free", "डेमो": "trial demo free", "फ्री": "free trial", "मुफ्त": "free trial",
    "டிரையல்": "trial demo free", "இலவச": "free trial", "டெமோ": "trial demo free",
    "ಟ್ರಯಲ್": "trial demo free", "ಉಚಿತ": "free trial", "ಡೆಮೊ": "trial demo free",
    "मोफत": "free trial", "ट्रायल": "trial demo free",
    "ট্রায়াল": "trial demo free", "ফ্রি": "free trial", "বিনামূল্যে": "free trial",

    # Freeze / refund / cancellation
    "రీఫండ్": "refund cancellation freeze", "క్యాన్సిల్": "cancellation refund", "ఫ్రీజ్": "freeze membership",
    "रिफंड": "refund cancellation freeze", "कैंसिल": "cancellation refund", "फ्रीज": "freeze membership", "वापसी": "refund",
    "ரீஃபண்ட்": "refund cancellation freeze", "ரத்து": "cancellation refund", "நிறுத்த": "freeze cancellation",
    "ರೀಫಂಡ್": "refund cancellation freeze", "ರದ್ದು": "cancellation refund", "ಫ್ರೀಜ್": "freeze membership",
    "रद्द": "cancellation refund", "परतावा": "refund cancellation",
    "রিফান্ড": "refund cancellation freeze", "বাতিল": "cancellation refund", "ফ্রিজ": "freeze membership",

    # Trainers / female trainer
    "ట్రైనర్": "trainer personal", "మహిళ": "female women trainer", "లేడీ": "female women trainer",
    "ट्रेनर": "trainer personal", "महिला": "female women trainer", "लेडी": "female women trainer",
    "பயிற்சியாளர்": "trainer personal", "பெண்": "female women trainer", "டிரெய்னர்": "trainer personal",
    "ತರಬೇತುದಾರ": "trainer personal", "ಮಹಿಳಾ": "female women trainer", "ಟ್ರೈನರ್": "trainer personal",
    "प्रशिक्षक": "trainer personal", "महिला": "female women trainer",
    "ট্রেইনার": "trainer personal", "প্রশিক্ষক": "trainer personal", "মহিলা": "female women trainer",

    # Facilities / lockers / steam bath
    "లాకర్": "locker facilities", "స్టీమ్": "steam bath facilities", "షవర్": "facilities changing",
    "लॉकर": "locker facilities", "स्टीम": "steam bath facilities", "सुविधा": "facilities",
    "லாக்கர்": "locker facilities", "ஸ்டீம்": "steam bath facilities", "வசதி": "facilities",
    "ಲಾಕರ್": "locker facilities", "ಸ್ಟೀಮ್": "steam bath facilities", "ಸೌಲಭ್ಯ": "facilities",
    "लॉकर": "locker facilities", "सोयी": "facilities",
    "লকার": "locker facilities", "স্টিম": "steam bath facilities", "সুবিধা": "facilities",

    # Injuries / physio / diabetes / medical
    "గాయం": "injury pain physiotherapy", "నొప్పి": "pain injury physiotherapy", "డయాబెటిస్": "diabetes medical fitness",
    "चोट": "injury pain physiotherapy", "दर्द": "pain injury physiotherapy", "डायबिटीज": "diabetes medical fitness", "शुगर": "diabetes medical fitness",
    "காயம்": "injury pain physiotherapy", "வலி": "pain injury physiotherapy", "நீரிழிவு": "diabetes medical fitness",
    "ಗಾಯ": "injury pain physiotherapy", "ನೋವು": "pain injury physiotherapy", "ಮಧುಮೇಹ": "diabetes medical fitness",
    "दुखापत": "injury pain physiotherapy", "वेदना": "pain injury physiotherapy", "मधुमेह": "diabetes medical fitness",
    "চোট": "injury pain physiotherapy", "ব্যথা": "pain injury physiotherapy", "ডায়াবেটিস": "diabetes medical fitness",
}


def _tokenize(text: str) -> List[str]:
    low = (text or "").lower()
    expanded = [low]
    for native_word, eng_aliases in _MULTILINGUAL_HINTS.items():
        if native_word in low:
            expanded.append(eng_aliases)
    combined = " ".join(expanded)
    tokens = re.findall(r"[a-z0-9]+", combined)
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS]


class LocalRAGService:
    def __init__(self, knowledge_dir: Path = None):
        if knowledge_dir is None:
            project_root = Path(__file__).resolve().parents[3]
            candidate = project_root / "business_config" / "knowledge"
            knowledge_dir = candidate if candidate.exists() else Path.cwd() / "business_config" / "knowledge"
        self.knowledge_dir = knowledge_dir
        self.chunks: List[Tuple[str, str, Counter, int]] = []  # (title, body, tf, length)
        self.idf: dict = {}
        self.avg_len: float = 1.0
        self.reload()

    def reload(self):
        """Load and index all .md and .txt knowledge files into memory."""
        self.chunks = []
        if not self.knowledge_dir.exists():
            print(f"[RAG] Knowledge folder not found at {self.knowledge_dir} (running without RAG)")
            return

        files = sorted(
            p for p in self.knowledge_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}
        )
        for path in files:
            try:
                raw = path.read_text(encoding="utf-8").strip()
            except Exception as e:
                print(f"[RAG] Failed reading {path.name}: {e}")
                continue
            for title, body in self._split_sections(raw, path.stem):
                tokens = _tokenize(f"{title} {body}")
                if tokens:
                    self.chunks.append((title, body, Counter(tokens), len(tokens)))

        if not self.chunks:
            print(f"[RAG] No knowledge chunks indexed in {self.knowledge_dir}")
            return

        n = len(self.chunks)
        self.avg_len = sum(c[3] for c in self.chunks) / n
        df: Counter = Counter()
        for _, _, tf, _ in self.chunks:
            for term in tf.keys():
                df[term] += 1
        self.idf = {
            term: math.log(1.0 + (n - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }
        print(f"[RAG] Indexed {n} chunks from {len(files)} file(s) in {self.knowledge_dir}")

    @staticmethod
    def _split_sections(text: str, fallback_title: str) -> List[Tuple[str, str]]:
        sections: List[Tuple[str, str]] = []
        parts = re.split(r"(?m)^##\s+", text)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            lines = part.splitlines()
            if len(lines) >= 2:
                title = lines[0].strip("# ").strip()
                body = " ".join(line.strip() for line in lines[1:] if line.strip())
            else:
                title = fallback_title
                body = lines[0].strip()
            if body:
                sections.append((title, body))
        return sections

    def retrieve(self, query: str, top_k: int = 2, min_score: float = 1.2) -> str:
        """Return top matching knowledge snippets in <1ms, or '' if query isn't a FAQ question."""
        if not self.chunks or not query:
            return ""

        t0 = time.perf_counter()
        q_tokens = _tokenize(query)
        if not q_tokens:
            return ""

        k1, b = 1.5, 0.75
        scored = []
        for title, body, tf, doc_len in self.chunks:
            score = 0.0
            for term in set(q_tokens):
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = self.idf.get(term, 0.0)
                denom = freq + k1 * (1.0 - b + b * (doc_len / self.avg_len))
                score += idf * (freq * (k1 + 1.0)) / denom
            if score >= min_score:
                scored.append((score, title, body))

        if not scored:
            return ""

        scored.sort(key=lambda x: x[0], reverse=True)
        picked = scored[:top_k]
        elapsed_ms = (time.perf_counter() - t0) * 1000
        titles = [t for _, t, _ in picked]
        print(f"[RAG] Matched {len(picked)} chunk(s) in {elapsed_ms:.2f}ms: {titles}")

        return "\n".join(f"- {title}: {body}" for _, title, body in picked)


rag_service = LocalRAGService()