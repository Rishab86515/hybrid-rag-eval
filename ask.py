"""Ask a question: prints the top passages with sources, plus a generated answer with --llm ollama."""
import argparse

from rag import Retrievers, ollama_up

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("question")
parser.add_argument("--mode", default="hybrid", choices=["vector", "bm25", "hybrid"])
parser.add_argument("-k", type=int, default=4, help="passages to show (default 4)")
parser.add_argument("--llm", choices=["none", "ollama"], default="none")
parser.add_argument("--model", default="llama3.2", help="Ollama chat model (default llama3.2)")
args = parser.parse_args()

docs = Retrievers().search(args.mode, args.question, args.k)
for i, d in enumerate(docs, start=1):
    print(f"[{i}] {d.metadata['source']} > {d.metadata['section']}  ({d.metadata['chunk_id']})")
    print("    " + d.page_content.split("\n", 1)[-1].replace("\n", "\n    ") + "\n")

if args.llm == "ollama":
    if not ollama_up():
        raise SystemExit("--llm ollama: no Ollama server on localhost:11434, showing passages only.")
    from langchain_ollama import ChatOllama

    context = "\n\n".join(f"[{i}] ({d.metadata['chunk_id']})\n{d.page_content}" for i, d in enumerate(docs, start=1))
    prompt = ("Answer the question using only the numbered passages below. Cite passages like [1]. "
              "If they do not contain the answer, say you don't know.\n\n"
              f"{context}\n\nQuestion: {args.question}")
    llm = ChatOllama(model=args.model, temperature=0, seed=42)
    print("Answer:\n" + llm.invoke(prompt).content)
