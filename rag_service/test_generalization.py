"""Temporary test fixture; never indexed as real course material."""
from pathlib import Path
from tempfile import TemporaryDirectory
import fitz
from fastapi.testclient import TestClient
from .api import create_app
def main():
    with TemporaryDirectory() as d:
        root=Path(d)/"materials"
        for subject,text in {"biology":"Photosynthesis converts light energy into chemical energy in green plants.","networks":"A router forwards network traffic between separate internet protocol networks."}.items():
            sub=root/subject;sub.mkdir(parents=True)
            pdf=fitz.open();p=pdf.new_page();p.insert_text((30,50),text);pdf.save(sub/"lecture.pdf");pdf.close()
        with TestClient(create_app(root)) as client:
            for topic,query in [("biology","photosynthesis light"),("networks","router forwards")]:
                res=client.post("/retrieve",json={"topic":topic,"query":query,"k":3})
                assert res.status_code==200
                chunks=res.json()["chunks"]
                assert chunks and all(c["doc"].startswith(topic+"/") for c in chunks)
            assert client.post("/retrieve",json={"topic":"unknown","query":"light","k":3}).status_code==503
    print("PASS: new subject folders, isolated retrieval, missing-topic error")
if __name__=="__main__":main()
