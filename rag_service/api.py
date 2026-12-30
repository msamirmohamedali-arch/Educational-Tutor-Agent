"""Animus retrieval and local course ingestion; no mock fallback."""
from contextlib import asynccontextmanager
import os,json,re,threading,socket
from pathlib import Path
import numpy as np
from fastapi import FastAPI,HTTPException,File,Form,UploadFile,Request,Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .course_upload import upload_documents,MAX_TOTAL
from pydantic import BaseModel,Field,field_validator
from sklearn.feature_extraction.text import TfidfVectorizer
from .corpus import build, MATERIALS
class RetrieveRequest(BaseModel):
    query:str=Field(min_length=1,max_length=4000)
    topic:str|None=Field(default=None,pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$")
    k:int=Field(default=3,ge=1,le=20)
    @field_validator("query")
    @classmethod
    def query_has_text(cls,v):
        if not v.strip():raise ValueError("query must not be blank")
        return v.strip()
class Chunk(BaseModel):
    doc:str
    page:int=Field(ge=1)
    text:str
    score:float
class RetrieveResponse(BaseModel):
    chunks:list[Chunk]
class Search:
    def __init__(self,rows,method="tfidf"):
        self.rows=rows; self.method=method
        texts=[r["text"] for r in rows]
        if method=="tfidf":
            self.vec=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)
            self.matrix=self.vec.fit_transform(texts)
        elif method=="hybrid":
            from .ollama_embeddings import embed
            self.vec=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)
            self.tfidf_matrix=self.vec.fit_transform(texts)
            self.dense_matrix=embed(texts)
        elif method=="ollama_dense":
            from .ollama_embeddings import embed
            self.matrix=embed(texts)
        elif method=="dense":
            import faiss
            from sentence_transformers import SentenceTransformer
            self.encoder=SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",device="cpu")
            matrix=np.asarray(self.encoder.encode(texts,normalize_embeddings=True),dtype="float32")
            self.index=faiss.IndexFlatIP(matrix.shape[1]);self.index.add(matrix)
        else:raise ValueError("RAG_METHOD must be tfidf, dense, ollama_dense or hybrid")
    def retrieve(self,query,k):
        if self.method=="tfidf":
            scores=(self.matrix@self.vec.transform([query]).T).toarray().ravel()
            ranked=[(int(i),float(scores[i])) for i in np.argsort(-scores,kind="stable") if scores[i]>0][:k]
        elif self.method=="hybrid":
            from .ollama_embeddings import embed

            sparse_scores=(
                self.tfidf_matrix @ self.vec.transform([query]).T
            ).toarray().ravel()

            q=embed([query],is_query=True)[0]
            dense_scores=self.dense_matrix @ q

            sparse_rank=[
                int(i) for i in np.argsort(-sparse_scores,kind="stable")
                if sparse_scores[i]>0
            ][:20]

            dense_rank=[
                int(i) for i in np.argsort(-dense_scores,kind="stable")
            ][:20]

            fusion={}

            for ranking in (sparse_rank,dense_rank):
                for rank,i in enumerate(ranking,start=1):
                    fusion[i]=fusion.get(i,0.0)+1.0/(60+rank)

            ranked=sorted(
                fusion.items(),
                key=lambda item:(-item[1],item[0])
            )[:k]

        elif self.method=="ollama_dense":
            from .ollama_embeddings import embed
            q=embed([query],is_query=True)[0]
            scores=self.matrix @ q
            ranked=[(int(i),float(scores[i])) for i in np.argsort(-scores,kind="stable")[:k]]
        else:
            q=np.asarray(self.encoder.encode([query],normalize_embeddings=True),dtype="float32")
            scores,ids=self.index.search(q,min(k,len(self.rows)))
            ranked=[(int(i),float(s)) for i,s in zip(ids[0],scores[0]) if i>=0]
        return [Chunk(doc=self.rows[i]["doc"],page=self.rows[i]["page"],text=self.rows[i]["text"],score=s) for i,s in ranked]
def create_app(materials=MATERIALS,method=None):
    materials=Path(materials)
    chosen=method or os.getenv("RAG_METHOD","tfidf")
    lock=threading.Lock()
    def snapshot():
        rows,reports=build(materials)
        indices={}
        if rows:
            indices[None]=Search(rows,chosen)
        for topic in sorted({r["topic"] for r in rows}):
            indices[topic]=Search([r for r in rows if r["topic"]==topic],chosen)
        aliases=materials.parent/"topic_aliases.json"
        if aliases.exists():
            for alias,config in json.loads(aliases.read_text(encoding="utf8")).items():
                selected=[r for r in rows if r["topic"]==config["source_topic"] and any(Path(r["doc"]).name.startswith(prefix) for prefix in config["file_prefixes"])]
                selected += [r for r in rows if r["topic"]==alias]
                unique={r["id"]:r for r in selected}
                if unique:
                    indices[alias]=Search(list(unique.values()),chosen)
        catalog=[]
        for topic in sorted({r["topic"] for r in reports}):
            docs=[r for r in reports if r["topic"]==topic]
            catalog.append({"id":topic,"name":topic.replace("_"," ").replace("-"," ").title(),
                            "files":len(docs),"pages":sum(r["pages"] for r in docs),
                            "chunks":sum(r["chunks"] for r in docs),
                            "documents":[{"doc":r["doc"],"pages":r["pages"],"chunks":r["chunks"]} for r in docs]})
        return indices,catalog

    @asynccontextmanager
    async def lifespan(app):
        app.state.snapshot=snapshot()
        yield

    app=FastAPI(title="Animus Course Retrieval",lifespan=lifespan)
    allowed=r"^http://(?:localhost|127\.0\.0\.1):(?:517[3-9]|5180)$"
    app.add_middleware(CORSMiddleware,allow_origin_regex=allowed,
                       allow_methods=["GET","POST"],allow_headers=["Content-Type","X-Animus-Local"])

    @app.middleware("http")
    async def guard_upload(request:Request,call_next):
        if request.url.path=="/courses/upload" and request.method=="POST":
            origin=request.headers.get("origin")
            if (origin and not re.fullmatch(allowed,origin)) or request.headers.get("x-animus-local")!="1":
                return JSONResponse(status_code=403,content={"detail":"Local course upload requires the Animus UI or local client."})
            trusted_clients = {"127.0.0.1", "::1"}

            proxy_host = os.getenv("ANIMUS_UPLOAD_PROXY", "").strip()

            if proxy_host:
                try:
                    trusted_clients.update(
                        info[4][0] for info in socket.getaddrinfo(proxy_host, None)
                    )
                except OSError:
                    pass

            if request.client is None or request.client.host not in trusted_clients:
                return JSONResponse(status_code=403,content={"detail":"Upload is available on the local machine only."})
            try:
                size=int(request.headers.get("content-length","0"))
            except ValueError:
                size=0
            if size<=0 or size>MAX_TOTAL+1024*1024:
                return JSONResponse(status_code=413,content={"detail":"Upload size is missing or exceeds the request limit."})
        return await call_next(request)

    @app.get("/courses")
    def list_courses():
        return {"courses":app.state.snapshot[1]}

    @app.post("/courses/upload")
    def upload(topic:str=Form(...),files:list[UploadFile]=File(...)):
        with lock:
            result,new=upload_documents(materials,topic,files,snapshot,build)
            if new is not None:
                app.state.snapshot=new
            course=next((c for c in app.state.snapshot[1] if c["id"]==topic),None)
            return {**result,"course":course}

    @app.post("/retrieve",response_model=RetrieveResponse)
    def retrieve(request:RetrieveRequest):
        index=app.state.snapshot[0].get(request.topic)
        if index is None:raise HTTPException(status_code=503,detail=f"No approved material indexed for topic {request.topic}")
        return RetrieveResponse(chunks=index.retrieve(request.query,request.k))
    return app
app=create_app()
