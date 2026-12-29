"""Local-only course ingestion: validated, bounded files and atomic index refresh."""
import hashlib, re, shutil, tempfile, zipfile
from pathlib import Path
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from pptx import Presentation

TOPIC_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
MAX_FILE = 30 * 1024 * 1024
MAX_TOTAL = 90 * 1024 * 1024
MAX_FILES = 8
MAX_PAGES = 300
MAX_EXPANDED = 150 * 1024 * 1024

def safe_name(name):
    # Remove both Windows and POSIX path separators, device names and trailing dots.
    leaf = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    suffix = Path(leaf).suffix.lower()
    if suffix not in (".pdf", ".pptx"):
        raise HTTPException(415, "Only PDF and PPTX lecture files are supported.")
    stem = re.sub(r"[^\w .()-]", "_", Path(leaf).stem, flags=re.UNICODE).strip(" .")[:96] or "lecture"
    return stem, suffix

def validate_document(path, suffix):
    try:
        if suffix == ".pdf":
            with path.open("rb") as stream:
                if b"%PDF-" not in stream.read(1024):
                    raise ValueError("PDF header missing")
            pdf = PdfReader(path)
            if pdf.is_encrypted:
                raise ValueError("encrypted PDF")
            count = len(pdf.pages)
        else:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(e.file_size for e in entries) > MAX_EXPANDED:
                    raise ValueError("PPTX exceeds expanded size limit")
                if any(e.flag_bits & 1 or e.filename.startswith(("/", "\\")) or ".." in e.filename.replace("\\","/").split("/") for e in entries):
                    raise ValueError("unsafe or encrypted PPTX entry")
                if "ppt/presentation.xml" not in archive.namelist():
                    raise ValueError("not a PowerPoint presentation")
            count = len(Presentation(path).slides)
        if not 1 <= count <= MAX_PAGES:
            raise ValueError(f"must contain 1–{MAX_PAGES} pages/slides")
    except Exception as exc:
        raise HTTPException(422, f"Invalid or unsupported {suffix} document: {type(exc).__name__}") from exc

def upload_documents(root, topic, files: list[UploadFile], rebuild, build):
    if not TOPIC_PATTERN.fullmatch(topic):
        raise HTTPException(422, "Use a course ID containing lowercase letters, digits, underscores or hyphens.")
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(422, f"Select 1–{MAX_FILES} lecture files.")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    target = root / topic
    if target.is_symlink():
        raise HTTPException(409, "Course folder is not a normal local folder.")
    uploaded, skipped, moved = [], [], []
    total = 0
    with tempfile.TemporaryDirectory(prefix="lecture-upload-", dir=root.parent) as td:
        temporary = Path(td)
        staging = temporary / topic
        staging.mkdir()
        for i, file in enumerate(files):
            stem, suffix = safe_name(file.filename)
            raw = temporary / f"{i}{suffix}"
            sha = hashlib.sha256()
            size = 0
            with raw.open("wb") as out:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    total += len(chunk)
                    if size > MAX_FILE or total > MAX_TOTAL:
                        raise HTTPException(413, "Upload exceeds 30 MiB per file or 90 MiB total.")
                    sha.update(chunk)
                    out.write(chunk)
            if not size:
                raise HTTPException(422, "Empty file.")
            digest = sha.hexdigest()
            final_name = f"{digest[:16]}_{stem}{suffix}"
            # Hash-prefix duplicate check applies only to uploads, and never overwrites.
            if any(p.is_file() and p.name.startswith(digest[:16] + "_") for p in target.glob("*")) or any(p.name.startswith(digest[:16]+"_") for p in staging.iterdir()):
                skipped.append(file.filename)
                continue
            validate_document(raw, suffix)
            raw.replace(staging / final_name)
            uploaded.append(final_name)
        if uploaded:
            try:
                rows, reports = build(temporary)
            except Exception as exc:
                raise HTTPException(422, "Could not extract text from every selected lecture.") from exc
            empty = [r["doc"] for r in reports if r["chunks"] == 0]
            if empty or not rows:
                raise HTTPException(422, "A lecture has no indexable text. Scanned/image-only files require OCR or reviewed vision captions first.")
            target.mkdir(parents=True, exist_ok=True)
            try:
                for name in uploaded:
                    dest = target / name
                    if dest.exists():
                        raise HTTPException(409, "File already exists; nothing was overwritten.")
                    shutil.move(str(staging / name), str(dest))
                    moved.append(dest)
                # Rebuild all search indices before exposing a new snapshot.
                result = rebuild()
            except Exception:
                for dest in moved:
                    dest.unlink(missing_ok=True)
                raise
        else:
            result = None
    return {"course_id":topic, "added":uploaded, "duplicates":skipped, "indexed":bool(uploaded)}, result
