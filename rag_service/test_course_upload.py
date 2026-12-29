"""Isolated local API tests; synthetic fixture, no private lectures needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import pymupdf
from fastapi.testclient import TestClient
from .api import create_app

def pdf(text):
    doc=pymupdf.open()
    doc.new_page().insert_text((25,50),text)
    data=doc.tobytes()
    doc.close()
    return data

def main():
    with TemporaryDirectory() as d:
        root=Path(d)/"materials"
        root.mkdir()
        app=create_app(root)
        with TestClient(app,client=("127.0.0.1",50000)) as c:
            assert c.get("/courses").json()=={"courses":[]}
            headers={"X-Animus-Local":"1","Origin":"http://localhost:5174"}
            lecture=pdf("Harris corner detection uses local intensity changes to identify image features.")
            form={"topic":"computer_vision"}
            files=[("files",("lecture.pdf",lecture,"application/pdf"))]
            assert c.post("/courses/upload",data=form,files=files).status_code==403
            bad=c.post("/courses/upload",data={"topic":"../bad"},files=files,headers=headers)
            assert bad.status_code==422,bad.text
            bad=c.post("/courses/upload",data=form,files=[("files",("a.pdf",b"fake","application/pdf"))],headers=headers)
            assert bad.status_code==422,bad.text
            r=c.post("/courses/upload",data=form,files=files,headers=headers)
            assert r.status_code==200,r.text
            assert r.json()["course"]["chunks"]>=1 and len(r.json()["added"])==1
            assert r.headers["access-control-allow-origin"]=="http://localhost:5174"
            response=c.post("/retrieve",json={"query":"Harris corner detection","topic":"computer_vision","k":3})
            assert response.status_code==200 and response.json()["chunks"],response.text
            assert all(set(x)=={"doc","page","text","score"} for x in response.json()["chunks"])
            dupe=c.post("/courses/upload",data=form,files=files,headers=headers)
            assert dupe.status_code==200 and len(dupe.json()["duplicates"])==1
            # Existing course gets another lecture, immediately searchable.
            nextdoc=pdf("Sobel edge detection estimates horizontal and vertical image intensity gradients.")
            r=c.post("/courses/upload",data=form,files=[("files",("second.pdf",nextdoc,"application/pdf"))],headers=headers)
            assert r.status_code==200 and r.json()["course"]["files"]==2,r.text
            assert "Sobel" in c.post("/retrieve",json={"query":"Sobel edge detection","topic":"computer_vision","k":1}).json()["chunks"][0]["text"]
            # Cross-topic and missing-topic behavior remain compatible.
            assert c.post("/retrieve",json={"query":"Harris","topic":None}).status_code==200
            assert c.post("/retrieve",json={"query":"Harris","topic":"unknown"}).status_code==503
            assert c.post("/courses/upload",data={"topic":"bad"},files=[("files",("empty.pdf",pdf("Hello"),"application/pdf"))],headers=headers).status_code==422
            assert not (root/"bad").exists()
        with TestClient(create_app(root),client=("127.0.0.1",50000)) as c:
            assert c.get("/courses").json()["courses"][0]["files"]==2
    print("PASS: upload, new/existing course, live retrieval, duplicate, bad file, local guard, restart persistence")
if __name__=="__main__":main()
