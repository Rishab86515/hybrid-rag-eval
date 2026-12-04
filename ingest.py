"""Load Markdown docs -> chunk -> ChromaDB (persisted in ./index) + chunk store for BM25."""
import argparse
from pathlib import Path

from rag import build_index

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--docs", default="docs", help="folder of .md files (default: docs)")
parser.add_argument("--embedder", default="auto", choices=["auto", "ollama", "local"],
                    help="auto = Ollama nomic-embed-text if a server answers on :11434, else local MiniLM")
args = parser.parse_args()

meta = build_index(Path(args.docs), args.embedder)
print(f"Indexed {meta['n_chunks']} chunks from {meta['n_docs']} docs with {meta['embedder']} -> index/")
