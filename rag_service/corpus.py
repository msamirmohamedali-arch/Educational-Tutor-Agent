"""Extract real course files, retaining original 1-based PDF page/slide numbers."""
from pathlib import Path
import os, json, re, unicodedata, hashlib
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parent
MATERIALS=Path(os.getenv("RAG_MATERIALS_DIR", str(ROOT/"materials")))
def topic_names(root=MATERIALS):
    return sorted(p.name for p in root.iterdir() if p.is_dir() and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",p.name)) if root.exists() else []
def page_text(path):
    if path.suffix.lower()==".pdf":
        for i,page in enumerate(PdfReader(path).pages,1):
            yield i,page.extract_text() or ""
    elif path.suffix.lower()==".pptx":
        from pptx import Presentation
        for i,slide in enumerate(Presentation(path).slides,1):
            yield i,"\n".join(s.text for s in slide.shapes if s.has_text_frame)
def clean(text):
    return re.sub(r"\s+"," ",unicodedata.normalize("NFKC",text)).strip()
def chunks_for(text,size=120,overlap=30):
    w=text.split()
    for start in range(0,len(w),size-overlap):
        yield start," ".join(w[start:start+size])
        if start+size>=len(w):break
def build(root=MATERIALS, visual_notes=None):
    notes_path=Path(visual_notes) if visual_notes else Path(
        os.getenv("RAG_VISUAL_NOTES", str(ROOT/"visual_notes.jsonl"))
    )
    notes={}
    if notes_path.exists():
        for line in notes_path.read_text(encoding="utf8").splitlines():
            if line.strip():
                r=json.loads(line);notes[(r["doc"],r["page"],r["sha256"])]=r
    corpus=[]; reports=[]
    for topic in topic_names(root):
        for path in sorted((root/topic).rglob("*")):
            if not path.is_file() or path.suffix.lower() not in (".pdf",".pptx"):continue
            pages=0;skipped=[]; count=0; visuals=0
            rel=path.relative_to(root).as_posix(); checksum=hashlib.sha256(path.read_bytes()).hexdigest()
            for page,raw in page_text(path):
                pages+=1
                text=clean(raw)
                annotation=notes.get((rel,page,checksum))
                if len(text.split())<8 and not annotation:
                    skipped.append(page);continue
                if len(text.split())>=8:
                    for start,chunk in chunks_for(text):
                        corpus.append({"id":f"{rel}:{page}:{start}","topic":topic,"doc":rel,"page":page,"text":chunk})
                        count+=1
                if annotation:
                    corpus.append({"id":f"{rel}:{page}:visual","topic":topic,"doc":rel,"page":page,
                                   "text":"[Visual description; "+annotation["provenance"]+"] "+annotation["description"]})
                    count+=1;visuals+=1
            reports.append({"doc":path.relative_to(root).as_posix(),"topic":topic,"pages":pages,"skipped_short_or_empty_pages":skipped,"chunks":count,"visual_chunks":visuals})
    return corpus,reports
def main():
    rows,report=build()
    out=ROOT/"outputs";out.mkdir(exist_ok=True)
    (out/"corpus.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf8")
    (out/"ingest_report.json").write_text(json.dumps({"sources":report,"total_chunks":len(rows)},indent=2),encoding="utf8")
    print(json.dumps({"sources":report,"total_chunks":len(rows)},indent=2))
if __name__=="__main__":main()
