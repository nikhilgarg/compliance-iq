import json
from pathlib import Path
import pdfplumber

DATA_DIR = Path("data")
OUTPUT_FILE = DATA_DIR / "processed" / "pages.json"
SOURCES = {
    "regulation": DATA_DIR / "regulations",
    "policy": DATA_DIR / "policies"
}

def extract_pdf(path: Path, doc_type:str) -> list[dict]:
    pages = []
    with pdfplumber.open(path) as pdf:
        for page_index, page in enumerate(pdf.pages, start = 1):
            pages.append({
                "file_name": path.name,
                "page": page_index,
                "text": page.extract_text() or "",
                "doc_type": doc_type,
                "tables": page.extract_tables()
            })        
    return pages

def main():
    all_pages = []
    for source_name, folder in SOURCES.items():
        for pdf_path in folder.glob("*.pdf"):
            pages = extract_pdf(pdf_path, source_name)
            empty = sum(1 for p in pages if not p["text"].strip())
            tables = sum(len(p["tables"]) for p in pages)
            print(f"Processed {pdf_path.name}: {empty} empty pages, {tables} tables")
            all_pages.extend(pages)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(all_pages, indent=2, ensure_ascii=False))
    print(f"\nSaved {len(all_pages)} pages to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()