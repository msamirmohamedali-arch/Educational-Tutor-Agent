import {useEffect,useRef,useState} from "react";
import {BookOpen,Upload,Plus,FileText,CheckCircle2,ArrowRight,Search} from "lucide-react";
import "./courseLibrary.css";

const RAG=(import.meta.env.VITE_RAG_BASE_URL||"http://127.0.0.1:8001").replace(/\/$/,"");
const slug=value=>value.trim().toLowerCase().replace(/[^a-z0-9_-]+/g,"_").replace(/^[_-]+|[_-]+$/g,"").slice(0,80);
async function jsonResponse(res){
  const body=await res.json().catch(()=>null);
  if(!res.ok)throw new Error(typeof body?.detail==="string"?body.detail:body?.detail?JSON.stringify(body.detail):`HTTP ${res.status}`);
  if(!body)throw new Error("Invalid course service response.");
  return body;
}
export async function getCourses(){return (await jsonResponse(await fetch(RAG+"/courses"))).courses;}
export default function CourseLibrary({courses,onCourses,onOpenTopic}){
  const [mode,setMode]=useState("new"),[title,setTitle]=useState(""),[existing,setExisting]=useState("");
  const [files,setFiles]=useState([]),[busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
  const [query,setQuery]=useState(""),[searchCourse,setSearchCourse]=useState(""),[chunks,setChunks]=useState(null),[searching,setSearching]=useState(false),[searchError,setSearchError]=useState("");
  const ref=useRef(null);
  useEffect(()=>{if(courses.length){setExisting(p=>p||courses[0].id);setSearchCourse(p=>p||courses[0].id);}},[courses]);
  async function refresh(){
    try{onCourses(await getCourses());setError("");}catch(e){setError("Course service: "+e.message);}
  }
  useEffect(()=>{refresh();},[]);
  const id=mode==="new"?slug(title):existing;
  async function upload(e){
    e.preventDefault();setError("");setNotice("");
    if(!id||!files.length)return;
    if(files.length>8||files.some(f=>f.size>30*1024*1024)||files.reduce((a,f)=>a+f.size,0)>90*1024*1024){setError("Limit: 8 files, 30 MiB each, 90 MiB total.");return;}
    const form=new FormData();form.append("topic",id);for(const f of files)form.append("files",f);
    setBusy(true);
    try{
      const result=await jsonResponse(await fetch(RAG+"/courses/upload",{method:"POST",headers:{"X-Animus-Local":"1"},body:form}));
      setNotice(`${result.added.length} new lecture(s) indexed. ${result.duplicates.length} duplicate(s) skipped.`);
      setFiles([]);if(ref.current)ref.current.value="";
      const updated=await getCourses();onCourses(updated);setExisting(id);setSearchCourse(id);setTitle("");setMode("existing");setChunks(null);
    }catch(e){setError(e.message);}finally{setBusy(false);}
  }
  async function search(e){
    e.preventDefault();setSearching(true);setChunks(null);setSearchError("");
    try{const result=await jsonResponse(await fetch(RAG+"/retrieve",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({topic:searchCourse,query:query.trim(),k:3})}));setChunks(result.chunks);}
    catch(e){setSearchError(e.message);}finally{setSearching(false);}
  }
  return <section className="course-library">
    <div className="section-heading"><h1>Course <span>Library</span></h1><p>Add lectures, index them and study your own approved material.</p></div>
    <div className="panel course-upload">
      <div className="panel-heading"><div><h3><Plus size={20}/> {mode==="new"?"Add New Course":"Add Lectures"}</h3><p>PDF or PowerPoint · indexed locally</p></div></div>
      <div className="course-tabs"><button type="button" className={mode==="new"?"primary-button":"secondary-button"} onClick={()=>setMode("new")} disabled={busy}>New course</button><button type="button" className={mode==="existing"?"primary-button":"secondary-button"} onClick={()=>setMode("existing")} disabled={busy||!courses.length}>Existing course</button></div>
      <form onSubmit={upload}>
        {mode==="new"?<label>Course name (English ID)<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="e.g. Computer Vision" required disabled={busy}/>{title&&<small>Course ID: {id||"Enter letters or numbers"}</small>}</label>:<label>Choose course<select value={existing} onChange={e=>setExisting(e.target.value)} disabled={busy}>{courses.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
        <label className="course-file-drop"><Upload size={28}/><strong>{files.length?`${files.length} lecture(s) selected`:"Choose lecture files"}</strong><small>PDF, PPTX · up to 8 files · 30 MiB each</small><input ref={ref} type="file" multiple accept=".pdf,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.presentationml.presentation" onChange={e=>setFiles(Array.from(e.target.files||[]))} disabled={busy}/></label>
        {files.length>0&&<ul className="course-file-list">{files.map((f,i)=><li key={i}>{f.name} <small>{(f.size/1024/1024).toFixed(1)} MiB</small></li>)}</ul>}
        <button className="primary-button" disabled={!id||!files.length||busy}><Upload size={17}/> {busy?"Uploading & indexing…":"Upload & index lectures"}</button>
      </form>
      {error&&<div className="api-error" role="alert">{error}</div>}{notice&&<div className="course-success" role="status"><CheckCircle2 size={18}/>{notice}</div>}
    </div>
    <div className="panel course-catalog"><div className="panel-heading"><div><h3>Your courses</h3><p>Indexed materials available to the tutor</p></div><button className="secondary-button" onClick={refresh}>Refresh</button></div>
      {courses.length===0&&<p>No course files indexed yet. Upload a lecture to start.</p>}
      {courses.map(c=><div className="course-row" key={c.id}><div className="course-row-icon"><BookOpen size={22}/></div><div className="course-row-info"><strong>{c.name}</strong><small>{c.files} lecture(s) · {c.pages} pages/slides · {c.chunks} chunks</small><details><summary>View lecture files</summary><ul>{c.documents.map(d=><li key={d.doc}>{d.doc.split("/").at(-1)} ({d.pages} pages/slides)</li>)}</ul></details></div><button className="secondary-button" disabled={!c.chunks} onClick={()=>onOpenTopic(c.id)}>Study <ArrowRight size={15}/></button><button className="secondary-button" onClick={()=>{setExisting(c.id);setMode("existing");}}>Add lecture</button></div>)}
    </div>
    <div className="panel course-search"><div className="panel-heading"><div><h3>Search lecture sources</h3><p>Check what retrieval returns before asking the tutor.</p></div></div><form onSubmit={search}><label>Course<select value={searchCourse} onChange={e=>setSearchCourse(e.target.value)}>{courses.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label>Question<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="What would you like to find?" required/></label><button className="primary-button" disabled={searching||!searchCourse||!query.trim()}><Search size={17}/>{searching?"Searching…":"Search sources"}</button></form>{searchError&&<div className="api-error" role="alert">{searchError}</div>}{chunks?.length===0&&<p>No matching course passages.</p>}{chunks?.map((c,i)=><article className="course-source" key={i}><strong><FileText size={16}/> {c.doc.split("/").at(-1)} · p.{c.page}</strong><p>{c.text}</p></article>)}</div>
    <p className="course-note">Course uploads are local. Do not share private lectures without permission. New courses support chat and retrieval; quizzes remain limited to the original supported topics. Image-only lectures require OCR or reviewed vision descriptions.</p>
  </section>;
}
