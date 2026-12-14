import json
from pathlib import Path
import pdfplumber
from docx import Document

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

def extract_docx(path: Path, doc_type: str) -> list[dict]:
    """Read one Word file. Word has no fixed pages, so it becomes one record."""
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    tables = [
        [[cell.text for cell in row.cells] for row in table.rows]
        for table in doc.tables
    ]
    return [{
        "doc_type": doc_type,
        "file_name": path.name,
        "page": None,
        "text": text,
        "tables": tables,
    }]

def main():
    all_pages = []
    for source_name, folder in SOURCES.items():
        files = sorted(list(folder.glob("*")))
        for file_path in files:
            if file_path.suffix.lower() == ".pdf":
                pages = extract_pdf(file_path, source_name)
            elif file_path.suffix.lower() == ".docx":
                pages = extract_docx(file_path, source_name)
            else:
                continue
            empty = sum(1 for p in pages if not p["text"].strip())
            tables = sum(len(p["tables"]) for p in pages)
            print(f"Processed {file_path.name}: {empty} empty pages, {tables} tables")
            all_pages.extend(pages)


    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(all_pages, indent=2, ensure_ascii=False))
    print(f"\nSaved {len(all_pages)} pages to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()