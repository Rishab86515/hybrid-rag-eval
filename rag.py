"""Core pipeline: chunking, embeddings, the three retrievers and Reciprocal Rank Fusion."""
import json
import os
import re
import shutil
import urllib.request
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi

INDEX_DIR = Path("index")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
OLLAMA_URL = "http://localhost:11434"

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")  # keep ChromaDB from phoning home: these are internal docs
for var in ("TRANSFORMERS_VERBOSITY", "HF_HUB_VERBOSITY"):
    os.environ.setdefault(var, "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")


# ---------- Ingest ----------

def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def chunk_markdown(path: Path) -> list[Document]:
    """Split one Markdown file by '##' section, then by size. Every chunk keeps doc + heading metadata.

    Chunk ids look like 'expense-policy#approval-limits' (or '...#approval-limits-2' when a long
    section is split), so the golden set can reference sections by a stable, readable id.
    """
    doc_id = path.stem
    sections = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section")]).split_text(path.read_text())
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for sec in sections:
        title = sec.metadata.get("title", doc_id)
        section = sec.metadata.get("section", "Overview")
        section_id = f"{doc_id}#{slug(section)}"
        for i, piece in enumerate(splitter.split_text(sec.page_content), start=1):
            chunks.append(Document(
                # Prefixing title + heading gives both BM25 and the embedder the context a bare paragraph lacks.
                page_content=f"{title} > {section}\n{piece}",
                metadata={"chunk_id": section_id if i == 1 else f"{section_id}-{i}",
                          "section_id": section_id, "doc_id": doc_id, "title": title,
                          "section": section, "source": str(path)},
            ))
    return chunks


def ollama_up() -> bool:
    try:
        urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=1)
        return True
    except OSError:
        return False


def get_embeddings(name: str):
    if name == "auto":
        name = "ollama" if ollama_up() else "local"
    if name == "ollama":
        from langchain_ollama import OllamaEmbeddings

        class NomicEmbeddings(OllamaEmbeddings):
            # nomic-embed-text is trained with task prefixes; without them retrieval quality drops.
            def embed_documents(self, texts):
                return super().embed_documents([f"search_document: {t}" for t in texts])

            def embed_query(self, text):
                return super().embed_query(f"search_query: {text}")

        return "ollama/nomic-embed-text", NomicEmbeddings(model="nomic-embed-text", base_url=OLLAMA_URL)
    if name == "local":
        from langchain_huggingface import HuggingFaceEmbeddings
        model = "sentence-transformers/all-MiniLM-L6-v2"
        return f"local/{model}", HuggingFaceEmbeddings(model_name=model, encode_kwargs={"normalize_embeddings": True})
    raise SystemExit(f"Unknown embedder '{name}' (use ollama, local or auto)")


def build_index(docs_dir: Path, embedder: str) -> dict:
    from langchain_chroma import Chroma

    chunks = [c for p in sorted(docs_dir.glob("*.md")) for c in chunk_markdown(p)]
    if not chunks:
        raise SystemExit(f"No .md files found in {docs_dir}")
    embedder_name, embeddings = get_embeddings(embedder)
    shutil.rmtree(INDEX_DIR, ignore_errors=True)  # rebuild from scratch: same docs -> same index
    Chroma.from_documents(chunks, embeddings, ids=[c.metadata["chunk_id"] for c in chunks],
                          persist_directory=str(INDEX_DIR / "chroma"),
                          collection_metadata={"hnsw:space": "cosine"})
    # BM25 is cheap to rebuild, so we persist the chunks (not the BM25 object) and rebuild on load.
    with open(INDEX_DIR / "chunks.jsonl", "w") as f:
        for c in chunks:
            f.write(json.dumps({"text": c.page_content, "metadata": c.metadata}) + "\n")
    meta = {"embedder": embedder_name, "embedder_arg": embedder_name.split("/")[0],
            "docs_dir": str(docs_dir), "n_docs": len({c.metadata["doc_id"] for c in chunks}),
            "n_chunks": len(chunks), "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP}
    (INDEX_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta


# ---------- Retrieval ----------

# Common English function words. Without this, BM25 on question-style queries ("how do I ...") rewards
# chunks that merely share words like "do", "i", "get".
STOPWORDS = set("""a an and are as at be by can do does for from get got has have how i if in is it its me my
of on or our should so that the their there this to was we what when where which who why will with you your""".split())


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", text.lower())  # keeps ids like err-db-503 intact
    return [t for t in tokens if t not in STOPWORDS]


class Retrievers:
    """Loads the persisted index and exposes vector, bm25 and hybrid search. Each returns ranked chunk Documents."""

    def __init__(self, rrf_k: int = 60, fetch_k: int = 20):
        from langchain_chroma import Chroma

        if not (INDEX_DIR / "meta.json").exists():
            raise SystemExit("No index found. Run `make ingest` first.")
        self.meta = json.loads((INDEX_DIR / "meta.json").read_text())
        self.chunks = [Document(page_content=r["text"], metadata=r["metadata"])
                       for r in map(json.loads, open(INDEX_DIR / "chunks.jsonl"))]
        self.by_id = {c.metadata["chunk_id"]: c for c in self.chunks}
        self.bm25 = BM25Okapi([tokenize(c.page_content) for c in self.chunks])
        _, embeddings = get_embeddings(self.meta["embedder_arg"])  # always query with the embedder used at ingest
        self.store = Chroma(persist_directory=str(INDEX_DIR / "chroma"), embedding_function=embeddings,
                            collection_metadata={"hnsw:space": "cosine"})
        self.rrf_k, self.fetch_k = rrf_k, fetch_k

    def vector(self, query: str, k: int) -> list[Document]:
        return self.store.similarity_search(query, k=k)

    def bm25_search(self, query: str, k: int) -> list[Document]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))  # index breaks ties -> deterministic
        return [self.chunks[i] for i in order[:k] if scores[i] > 0]

    def hybrid(self, query: str, k: int) -> list[Document]:
        ranked_lists = [[d.metadata["chunk_id"] for d in self.vector(query, self.fetch_k)],
                        [d.metadata["chunk_id"] for d in self.bm25_search(query, self.fetch_k)]]
        return [self.by_id[cid] for cid, _ in rrf(ranked_lists, k=self.rrf_k)[:k]]

    def search(self, mode: str, query: str, k: int) -> list[Document]:
        return {"vector": self.vector, "bm25": self.bm25_search, "hybrid": self.hybrid}[mode](query, k)


def rrf(ranked_lists: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion (Cormack et al., 2009).

    score(d) = sum over lists of 1 / (k + rank_of_d_in_list), ranks starting at 1.
    Only ranks matter, so BM25 scores and cosine similarities never need to be put on the same scale.
    A larger k flattens the curve (less weight on being #1); 60 is the value from the paper.
    """
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))  # id breaks ties -> deterministic
