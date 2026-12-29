"""Animus retrieval service: one endpoint, no mock fallback."""
from contextlib import asynccontextmanager
import os,json
from pathlib import Path
import numpy as np
from fastapi import FastAPI,HTTPException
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
        elif method=="dense":
            import faiss
            from sentence_transformers import SentenceTransformer
            self.encoder=SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",device="cpu")
            matrix=np.asarray(self.encoder.encode(texts,normalize_embeddings=True),dtype="float32")
            self.index=faiss.IndexFlatIP(matrix.shape[1]);self.index.add(matrix)
        else:raise ValueError("RAG_METHOD must be tfidf or dense")
    def retrieve(self,query,k):
        if self.method=="tfidf":
            scores=(self.matrix@self.vec.transform([query]).T).toarray().ravel()
            ranked=[(int(i),float(scores[i])) for i in np.argsort(-scores,kind="stable") if scores[i]>0][:k]
        else:
            q=np.asarray(self.encoder.encode([query],normalize_embeddings=True),dtype="float32")
            scores,ids=self.index.search(q,min(k,len(self.rows)))
            ranked=[(int(i),float(s)) for i,s in zip(ids[0],scores[0]) if i>=0]
        return [Chunk(doc=self.rows[i]["doc"],page=self.rows[i]["page"],text=self.rows[i]["text"],score=s) for i,s in ranked]
def create_app(materials=MATERIALS,method=None):
    @asynccontextmanager
    async def lifespan(app):
        rows,_=build(materials)
        app.state.indices={}
        if rows:
            app.state.indices[None]=Search(rows,method or os.getenv("RAG_METHOD","tfidf"))
        for topic in sorted({r["topic"] for r in rows}):
            app.state.indices[topic]=Search([r for r in rows if r["topic"]==topic],method or os.getenv("RAG_METHOD","tfidf"))
        # Optional aliases preserve the original backend topic without copying PDFs.
        aliases=Path(materials).parent/"topic_aliases.json"
        if aliases.exists():
            for alias,config in json.loads(aliases.read_text(encoding="utf8")).items():
                selected=[r for r in rows if r["topic"]==config["source_topic"] and any(Path(r["doc"]).name.startswith(prefix) for prefix in config["file_prefixes"])]
                selected += [r for r in rows if r["topic"]==alias]
                if selected:
                    app.state.indices[alias]=Search(selected,method or os.getenv("RAG_METHOD","tfidf"))
        yield
    app=FastAPI(title="Animus Course Retrieval",lifespan=lifespan)
    @app.post("/retrieve",response_model=RetrieveResponse)
    def retrieve(request:RetrieveRequest):
        index=app.state.indices.get(request.topic)
        if index is None:raise HTTPException(status_code=503,detail=f"No approved material indexed for topic {request.topic}")
        return RetrieveResponse(chunks=index.retrieve(request.query,request.k))
    return app
app=create_app()
