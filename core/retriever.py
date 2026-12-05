import io
import os
import re
import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(ROOT, "data", "docs")


def _chunk_text(text: str, source_name: str, chunk_words: int = 160, overlap: int = 35):
    words = text.split()
    chunks = []
    if not words:
        return chunks
    step = max(chunk_words - overlap, 40)
    for idx, i in enumerate(range(0, len(words), step), start=1):
        snippet = " ".join(words[i : i + chunk_words]).strip()
        if snippet:
            chunks.append({
                "doc": source_name,
                "section": f"Excerpt {idx}",
                "text": snippet,
            })
    return chunks


def extract_document_chunks(file_bytes: bytes, filename: str):
    """Extract text chunks from uploaded PDF, TXT, or MD files."""
    fname = filename.lower()
    raw_text = ""
    if fname.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [p.extract_text() or "" for p in reader.pages]
        raw_text = "\n\n".join(pages)
    else:
        raw_text = file_bytes.decode("utf-8", errors="ignore")
    return _chunk_text(raw_text, source_name=f"Uploaded: {filename}")


class Retriever:
    def __init__(self, docs_dir=DOCS_DIR, extra_chunks=None):
        self.chunks = []
        if os.path.isdir(docs_dir):
            for fname in sorted(os.listdir(docs_dir)):
                if not fname.endswith((".md", ".txt")):
                    continue
                path = os.path.join(docs_dir, fname)
                with open(path, encoding="utf-8") as f:
                    raw = f.read()
                sections = re.split(r"\n(?=##\s)", raw)
                for sec in sections:
                    lines = [ln.strip() for ln in sec.strip().splitlines() if ln.strip()]
                    if not lines:
                        continue
                    title = lines[0].lstrip("#").strip()
                    body = " ".join(lines[1:]) if len(lines) > 1 else title
                    self.chunks.append({"doc": fname, "section": title, "text": f"{title}: {body}"})

        if extra_chunks:
            self.chunks.extend(extra_chunks)

        corpus = [c["text"] for c in self.chunks] or ["empty"]
        self.vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self.mat = self.vec.fit_transform(corpus)

    def search(self, query, k=3):
        if not self.chunks:
            return []
        qv = self.vec.transform([query])
        sims = cosine_similarity(qv, self.mat)[0]
        top_idx = np.argsort(sims)[::-1][:k]
        return [
            {**self.chunks[i], "score": round(float(sims[i]), 4)}
            for i in top_idx
            if sims[i] > 0.01
        ]

    def context_for(self, query, k=3):
        hits = self.search(query, k=k)
        if not hits:
            return "", [], 0.0
        ctx = "\n\n".join(f"[{h['doc']} | {h['section']}]\n{h['text']}" for h in hits)
        return ctx, hits, hits[0]["score"]