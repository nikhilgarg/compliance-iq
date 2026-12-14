import json
import shutil
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

PAGES_FILE = Path("data/processed/pages.json")
CHROMA_DIR = "chroma_db"
COLLECTIONS = {"regulation": "regulations", "policy": "policies"}


def table_to_text(table: list[list]) -> str:
    return "\n".join(" | ".join(cell or "" for cell in row) for row in table)


def load_documents() -> list[Document]:
    pages = json.loads(PAGES_FILE.read_text())
    docs = []
    for p in pages:
        text = p["text"]
        # pdfplumber's text already includes PDF tables; Word tables are separate
        if p["page"] is None:
            for table in p["tables"]:
                text += "\n\n" + table_to_text(table)
        if not text.strip():
            continue
        docs.append(Document(
            page_content=text,
            metadata={
                "doc_type": p["doc_type"],
                "file_name": p["file_name"],
                "page": p["page"] or 0,  # Chroma metadata can't be None
            },
        ))
    return docs


def main():
    docs = load_documents()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = splitter.split_documents(docs)

    # Rebuild from scratch on every run so chunks aren't duplicated
    shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    for doc_type, collection in COLLECTIONS.items():
        subset = [c for c in chunks if c.metadata["doc_type"] == doc_type]
        Chroma.from_documents(
            subset,
            embeddings,
            collection_name=collection,
            persist_directory=CHROMA_DIR,
        )
        print(f"{collection}: {len(subset)} chunks stored")

    # Quick check: search the policies for a sample requirement
    store = Chroma(
        collection_name="policies",
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )
    query = "incident reporting timeline for cyber security breaches"
    for doc in store.similarity_search(query, k=3):
        print(f"\n[{doc.metadata['file_name']} p.{doc.metadata['page']}]")
        print(doc.page_content[:200])


if __name__ == "__main__":
    main()