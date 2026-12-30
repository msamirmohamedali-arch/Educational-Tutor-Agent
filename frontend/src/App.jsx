
import { useState, useEffect } from "react";
import {
  BookOpen, LayoutDashboard, MessageCircle, Brain, Trophy,
  Settings, Search, Bell, Send, Plus, ChevronRight,
  Code2, Target, Clock, TrendingUp, Menu, X, Sparkles,
  CheckCircle2, Circle, ArrowRight, RotateCcw, GraduationCap,
  Network, BarChart3, Layers, Zap
} from "lucide-react";
import "./index.css";
import VisualLearning from "./VisualLearning.jsx";
import DynamicVisual from "./DynamicVisual.jsx";
import {QuestionOrigin, GradingFeedback, NextActivity} from "./LearningDetails.jsx";
import ResponseVisual from "./ResponseVisual.jsx";
import CourseLibrary, {getCourses} from "./CourseLibrary.jsx";

const API = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");
const STUDENT = "s_001";

const defaultTopics = [
  { id: "sorting", name: "Sorting Algorithms", icon: Layers },
  { id: "graph_traversal", name: "Graph Traversal", icon: Network },
  { id: "gradient_descent", name: "Gradient Descent", icon: TrendingUp }
];

// Set comma-separated topic IDs only after the shared backend supports them.
const configured = (import.meta.env.VITE_TOPICS || "").split(",").map(t=>t.trim()).filter(t=>/^[a-z0-9][a-z0-9_-]{0,79}$/.test(t));
const topics = configured.length ? [...new Set(configured)].map(id=>defaultTopics.find(t=>t.id===id)||({id,name:id.replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase()),icon:BookOpen})) : defaultTopics;
const visualTopics = ["gradient_descent","sorting","graph_traversal"];
async function readResponse(response) {
  const text = await response.text();
  let data; try { data=JSON.parse(text); } catch { data=null; }
  if (!response.ok) {
    const detail = data?.error?.message ?? data?.detail ?? text;
    throw new Error(`HTTP ${response.status}: ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
  }
  if (data === null) throw new Error("The backend returned an invalid JSON response.");
  return data;
}
function App() {
  const [page, setPage] = useState("dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! I'm Animus, your AI study companion. What course concept would you like to explore today?"
    }
  ]);
  const [message, setMessage] = useState("");
  const [topic, setTopic] = useState(topics[0].id);
  const [chatTopic,setChatTopic]=useState("gradient_descent");
  const [courses,setCourses]=useState([]);
  const chatTopics=[...new Map([...topics,...courses.map(c=>({id:c.id,name:c.name,icon:BookOpen}))].map(t=>[t.id,t])).values()];
  useEffect(()=>{getCourses().then(setCourses).catch(()=>{});},[]);

  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [nextActivity,setNextActivity]=useState(null);
  const [activityError,setActivityError]=useState("");
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [results, setResults] = useState({});
  const [difficulty, setDifficulty] = useState("easy");
  const [quizLoading, setQuizLoading] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);
  const [progressError,setProgressError]=useState("");
  const [quizError,setQuizError]=useState("");
  const [submitting,setSubmitting]=useState(false);
  const [visualTopic,setVisualTopic]=useState("gradient_descent");
  const [visualQuery,setVisualQuery]=useState("");

  const loadProgress=async()=>{
    try {
      const data=await readResponse(await fetch(`${API}/students/${STUDENT}/progress`));
      setProgress(data);setProgressError("");setApiOnline(true);
    } catch(e){setProgressError(e.message);setApiOnline(false);}
  };
  const loadNextActivity=async()=>{
    try {
      const data=await readResponse(
        await fetch(`${API}/students/${STUDENT}/next-activity`)
      );
      setNextActivity(data);
      setActivityError("");
    } catch(e){
      setNextActivity(null);
      setActivityError(e.message);
    }
  };

  useEffect(()=>{
    loadProgress();
    loadNextActivity();
  },[]);

  const sendMessage = async () => {
    if (!message.trim() || loading) return;

    const current = message.trim();
    setMessages(prev => [...prev, { role: "user", text: current }]);
    setMessage("");
    setLoading(true);

    try {
      const response = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: STUDENT,
          topic: chatTopic || null,
          message: current
        })
      });

      const data = await readResponse(response);
      setMessages(prev => [...prev, {
        role: "assistant",
        text: data.answer,
        sources: data.sources, topic:chatTopic, query:current, visualization:data.visualization, showVisual: /visual|graph|plot|draw|3d|diagram|رسم|شكل/i.test(current) || Boolean(data.visualization)
      }]);setApiOnline(true);
    } catch (e) {
      setMessages(prev=>[...prev,{role:"error",text:e.message}]);
    } finally {
      setLoading(false);
    }
  };

  const generateQuiz = async () => {
    setQuizLoading(true);
    setQuizError("");
    setQuestions([]);
    setAnswers({});
    setResults({});

    try {
      const response = await fetch(`${API}/quiz/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: STUDENT,
          topic,
          difficulty,
          count: 3
        })
      });
      const data = await readResponse(response);
      setQuestions(data.questions);
      setApiOnline(true);
    } catch (e) {
      setQuizError(e.message);
    } finally {
      setQuizLoading(false);
    }
  };

  const submitQuiz = async () => {
    if(submitting)return;
    setSubmitting(true);setQuizError("");
    const failures=[];
    try {
      for (const q of questions) {
        if (!answers[q.question_id]?.trim() || results[q.question_id]) continue;
        try {
          const response = await fetch(`${API}/quiz/submit`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({student_id:STUDENT,question_id:q.question_id,answer:answers[q.question_id]})
          });
          const data=await readResponse(response);
          setResults(prev=>({...prev,[q.question_id]:data}));
        } catch(e){failures.push(`${q.question_id}: ${e.message}`);}
      }
      setQuizError(failures.join("\n"));
      await Promise.all([loadProgress(),loadNextActivity()]);
    } finally {setSubmitting(false);}
  };

  const mastery = progress?.topics || [];
  const progressTopics=[...new Map([
    ...mastery.map(m=>({
      id:m.topic,
      name:m.topic.replaceAll("_"," "),
      icon:BookOpen
    })),
    ...chatTopics
  ].map(t=>[t.id,t])).values()];
  const average = mastery.length ? Math.round(mastery.reduce((sum,t)=>sum+t.mastery,0)/mastery.length*100) : null;
  const displayCount=(n)=>progress?n:"—";

  const nav = [
    { id: "dashboard", label: "Overview", icon: LayoutDashboard },
    { id: "chat", label: "AI Tutor", icon: MessageCircle },
    { id: "courses", label: "Course Library", icon: BookOpen },
    { id: "quiz", label: "Practice & Quizzes", icon: Brain },
    { id: "progress", label: "My Progress", icon: BarChart3 },
    { id: "visuals", label: "Visual Learning", icon: Layers }
  ];

  const openActivity=activity=>{
    if(activity.type==="explain"){
      setChatTopic(activity.topic);
      setMessage(prev=>prev.trim()?prev:`Explain the main concepts of ${activity.topic.replaceAll("_"," ")}.`);
      go("chat");
    } else {
      setTopic(activity.topic);
      setDifficulty(activity.difficulty);
      go("quiz");
    }
  };

  const recommendation=<NextActivity
    data={nextActivity}
    error={activityError}
    topics={progressTopics}
    onOpen={openActivity}
    onRetry={loadNextActivity}
    disabled={loading||quizLoading||submitting}
  />;

  const go = id => {
    setPage(id);
    setMobileMenu(false);
  };

  return (
    <div className="app-shell">
      {mobileMenu && <div className="mobile-overlay" onClick={() => setMobileMenu(false)} />}
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon"><Brain size={23}/></div>
          <div><h2>animus<span>.</span></h2><small>CS LEARNING COMPANION</small></div>
          <button className="close-menu" onClick={() => setMobileMenu(false)}><X/></button>
        </div>

        <div className="nav-label">WORKSPACE</div>
        <nav>
          {nav.map(item => {
            const Icon = item.icon;
            return (
              <button key={item.id}
                className={`nav-item ${page === item.id ? "active" : ""}`}
                onClick={() => go(item.id)}>
                <Icon size={19}/><span>{item.label}</span>
                {page === item.id && <span className="active-dot"/>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="upgrade-card">
            <div className="upgrade-icon"><Sparkles size={18}/></div>
            <strong>Keep growing!</strong>
            <p>Every question brings you closer to mastery.</p>
          </div>
          <div className="student-profile">
            <div className="avatar">S</div>
            <div><strong>Student</strong><small>ID: {STUDENT}</small></div>
            <Settings size={18} className="profile-settings"/>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-toggle" onClick={() => setMobileMenu(true)}><Menu/></button>
          <div className="breadcrumb">Workspace <ChevronRight size={15}/> <strong>{nav.find(n => n.id === page)?.label}</strong></div>
          <div className="top-actions">
            <div className={`connection ${apiOnline ? "online" : ""}`}>
              <span/> {apiOnline ? "Connected" : "Not connected"}
            </div>
            <button className="icon-button"><Bell size={19}/></button>
            <div className="top-avatar">S</div>
          </div>
        </header>

        <div className="page-content">
          {(page==="dashboard"||page==="progress") && progressError && <div className="api-error" role="alert">Progress unavailable: {progressError} <button className="secondary-button" onClick={loadProgress}>Retry</button></div>}
          {page === "dashboard" && (
            <>
              <section className="welcome-row">
                <div>
                  <div className="eyebrow"><Sparkles size={14}/> YOUR LEARNING SPACE</div>
                  <h1>Welcome back, <span>Student!</span></h1>
                  <p>Ready to turn today's curiosity into knowledge?</p>
                </div>
                <button className="primary-button" onClick={() => go("courses")}><Plus size={17}/> Add New Course</button>
              </section>

              <section className="hero-card">
                <div className="hero-content">
                  <span className="hero-tag">YOUR PERSONAL AI COMPANION</span>
                  <h2>Learn smarter.<br/><span>Think deeper.</span></h2>
                  <p>Explore Computer Science concepts, practice with intelligent quizzes, and build real understanding at your own pace.</p>
                  <button className="hero-button" onClick={() => go("quiz")}>Start practicing <ArrowRight size={17}/></button>
                </div>
                <div className="hero-art">
                  <div className="orbit orbit-one"/><div className="orbit orbit-two"/>
                  <div className="brain-circle"><Brain size={85}/><Sparkles className="brain-spark" size={25}/></div>
                  <div className="float-chip chip-one"><Code2 size={17}/> Computer Science</div>
                  <div className="float-chip chip-two"><Zap size={17}/> AI Powered</div>
                </div>
              </section>

              <section className="stats-grid">
                <div className="stat-card"><div className="stat-icon purple"><Target/></div><span>Overall mastery</span><strong>{average===null?"—":average+"%"}</strong><small>Across your topics</small></div>
                <div className="stat-card"><div className="stat-icon blue"><BookOpen/></div><span>Topics explored</span><strong>{displayCount(mastery.length)}</strong><small>Learning areas</small></div>
                <div className="stat-card"><div className="stat-icon green"><Trophy/></div><span>Total attempts</span><strong>{displayCount(mastery.reduce((s,t)=>s+t.attempts,0))}</strong><small>Keep it up!</small></div>
                <div className="stat-card"><div className="stat-icon orange"><TrendingUp/></div><span>API status</span><strong className="status-text">{apiOnline?"Connected":"Offline"}</strong><small>Live backend</small></div>
              </section>

              {recommendation}
              <section className="dashboard-grid">
                <div className="panel topic-panel">
                  <div className="panel-heading"><div><h3>Your learning topics</h3><p>Track your mastery across subjects</p></div><button className="text-button" onClick={() => go("progress")}>View all <ArrowRight size={15}/></button></div>
                  {progressTopics.map(t => {
                    const item = mastery.find(m => m.topic === t.id);
                    const value = item ? Math.round(item.mastery*100) : null;
                    const Icon = t.icon;
                    return <div className="topic-row" key={t.id}>
                      <div className="topic-icon"><Icon size={20}/></div>
                      <div className="topic-info"><strong>{t.name}</strong><small>{item?item.attempts+" practice attempts":"No recorded data"}</small><div className="progress-track"><div style={{width: `${value??0}%`}}/></div></div>
                      <strong className="topic-percent">{value===null?"—":value+"%"}</strong>
                    </div>;
                  })}
                </div>
                <div className="panel activity-panel">
                  <div className="panel-heading"><div><h3>Quick actions</h3><p>Choose your next step</p></div></div>
                  <button className="action-row" onClick={() => go("chat")}><div className="action-icon purple"><MessageCircle/></div><div><strong>Ask the AI Tutor</strong><small>Get explanations for any concept</small></div><ChevronRight/></button>
                  <button className="action-row" onClick={() => go("quiz")}><div className="action-icon blue"><Brain/></div><div><strong>Take a practice quiz</strong><small>Test your knowledge</small></div><ChevronRight/></button>
                  <button className="action-row" onClick={() => go("visuals")}><div className="action-icon green"><Layers/></div><div><strong>Explore visual learning</strong><small>See concepts in action</small></div><ChevronRight/></button>
                </div>
              </section>
            </>
          )}

          {page === "courses" && <CourseLibrary courses={courses} onCourses={setCourses} onOpenTopic={id=>{setChatTopic(id);go("chat")}}/>}
          {page === "chat" && (
            <section className="chat-layout">
              <div className="section-heading"><div className="eyebrow"><Sparkles size={14}/> AI LEARNING ASSISTANT</div><h1>Chat with <span>Animus</span></h1><p>Your personal Computer Science tutor, ready to help.</p></div>
              <div className="chat-panel">
                <div className="chat-header"><div className="bot-avatar"><Brain/></div><div><strong>Animus AI Tutor</strong><small><span className="live-dot"/> Your learning companion</small></div><span className="chat-badge">CS EXPERT</span></div>
                <div className="chat-messages">
                  {messages.map((m,i)=>m.role==="error"?<div className="api-error" role="alert" key={i}>{m.text}</div>:<div className={`message-row ${m.role} ${m.showVisual?"has-visual":""}`} key={i}><div className="message-avatar">{m.role==="assistant"?<Brain size={17}/>:"S"}</div><div className="message-bubble"><small>{m.role==="assistant"?"ANIMUS":"YOU"}</small><p>{m.text}</p>{m.sources?.length>0&&<small>Sources: {m.sources.map(s=>`${s.doc}, p.${s.page}`).join(" · ")}</small>}
                    {m.role==="assistant"&&m.visualization&&<ResponseVisual spec={m.visualization}/>}
                    {m.role==="assistant"&&m.topic&&<div style={{marginTop:10}}><button className="secondary-button" onClick={()=>{setVisualTopic(m.topic);setVisualQuery(m.query||"");go("visuals")}}>Explore topic visually</button>{m.showVisual&&visualTopics.includes(m.topic)&&<VisualLearning key={m.topic} initialTopic={m.topic} compact/>}</div>}
                  </div></div>)}
                  {loading && <div className="typing">Animus is thinking...</div>}
                </div>
                <div className="chat-controls"><label>Course / topic</label><select value={chatTopic} onChange={e=>setChatTopic(e.target.value)}>{chatTopics.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select><button className="secondary-button" onClick={()=>go("courses")}><Plus size={15}/> Add lecture</button></div>
                <form className="chat-input" onSubmit={e=>{e.preventDefault();sendMessage();}}><input value={message} onChange={e=>setMessage(e.target.value)} placeholder="Ask anything about Computer Science..." /><button disabled={loading || !message.trim()}><Send size={18}/></button></form>
                <div className="chat-disclaimer">Animus can make mistakes. Verify important information with your course materials.</div>
              </div>
            </section>
          )}

          {page === "quiz" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><Brain size={14}/> KNOWLEDGE CHECK</div><h1>Practice & <span>Quizzes</span></h1><p>Challenge yourself and strengthen your understanding.</p></div>
              <div className="panel quiz-settings">
                <div><label>Choose a topic</label><select value={topic} disabled={quizLoading||submitting} onChange={e=>setTopic(e.target.value)}>{chatTopics.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
                <div><label>Difficulty</label><select value={difficulty} disabled={quizLoading||submitting} onChange={e=>setDifficulty(e.target.value)}><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></div>
                <button className="primary-button" onClick={generateQuiz} disabled={quizLoading||submitting}>{quizLoading ? "Generating..." : <><Sparkles size={17}/> Generate quiz</>}</button>
              </div>
              {quizError&&<div className="api-error" role="alert">{quizError}</div>}
              {questions.length === 0 && !quizError && <div className="empty-quiz"><div className="empty-icon"><Brain size={35}/></div><h3>Ready to test your knowledge?</h3><p>Select a topic and difficulty, then generate your personalized quiz.</p></div>}
              {questions.map((q,i)=><div className="panel question-card" key={q.question_id}><div className="question-meta"><span>QUESTION {i+1} OF {questions.length}</span><span className="difficulty">{q.difficulty}</span>
<QuestionOrigin origin={q.origin}/></div><h3>{q.prompt}</h3>{q.options?.length ? q.options.map((option,j)=><button key={j} className={`answer-option ${answers[q.question_id]===option?"selected":""}`} disabled={Boolean(results[q.question_id])||submitting} onClick={()=>setAnswers(prev=>({...prev,[q.question_id]:option}))}><span>{String.fromCharCode(65+j)}</span>{option}{answers[q.question_id]===option && <CheckCircle2 size={18}/>}</button>):<textarea className="text-answer" aria-label={`Answer question ${i+1}`} placeholder="Write your answer..." value={answers[q.question_id]||""} disabled={Boolean(results[q.question_id])||submitting} onChange={e=>setAnswers(prev=>({...prev,[q.question_id]:e.target.value}))}/>}{results[q.question_id] && <GradingFeedback result={results[q.question_id]}/>}</div>)}
              {questions.length>0 && <button className="primary-button submit-quiz" onClick={submitQuiz} disabled={submitting||questions.some(q=>!answers[q.question_id]?.trim())||questions.every(q=>results[q.question_id])}>{submitting?"Submitting...":"Submit answers"} <ArrowRight size={17}/></button>}
            </section>
          )}

          {page === "progress" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><TrendingUp size={14}/> YOUR ACHIEVEMENTS</div><h1>My <span>Progress</span></h1><p>Understand your strengths and discover where to improve.</p></div>
              <div className="stats-grid">
                <div className="stat-card"><div className="stat-icon purple"><Target/></div><span>Average mastery</span><strong>{average===null?"—":average+"%"}</strong><small>Across all topics</small></div>
                <div className="stat-card"><div className="stat-icon blue"><BookOpen/></div><span>Topics tracked</span><strong>{displayCount(mastery.length)}</strong><small>Active subjects</small></div>
                <div className="stat-card"><div className="stat-icon green"><Trophy/></div><span>Total attempts</span><strong>{displayCount(mastery.reduce((s,t)=>s+t.attempts,0))}</strong><small>Practice sessions</small></div>
              </div>
              <div className="panel progress-panel"><div className="panel-heading"><div><h3>Topic mastery</h3><p>Your understanding by subject</p></div></div>
                {progressTopics.map(t=>{const item=mastery.find(m=>m.topic===t.id);const val=item?Math.round(item.mastery*100):null;return <div className="mastery-row" key={t.id}><div className="mastery-label"><strong>{t.name}</strong><strong>{val===null?"—":val+"%"}</strong></div><div className="progress-track large"><div style={{width:`${val??0}%`}}/></div><small>{item?item.attempts+" attempts recorded":"No recorded data"}</small></div>;})}
              </div>
              {recommendation}
              <div className="panel misconceptions"><div className="panel-heading"><div><h3>Areas to review</h3><p>Common misconceptions identified from your attempts</p></div></div>{(progress?.top_misconceptions||[]).length ? progress?.top_misconceptions.map((m,i)=><div className="misconception-row" key={i}><div><Target size={17}/><strong>{m.tag.replaceAll("_"," ")}</strong></div><span>{m.count} occurrences</span></div>) : <p className="muted">No misconception data available yet. Keep practicing!</p>}</div>
            </section>
          )}

          {page === "visuals" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><Layers size={14}/> LEARN BY SEEING</div><h1>Visual <span>Learning</span></h1><p>Explore the algorithms with step-by-step interactive visualizations.</p></div>
              <DynamicVisual
                key={JSON.stringify([visualTopic,visualQuery])}
                courses={chatTopics}
                initialTopic={visualTopic}
                initialQuery={visualQuery}
                api={API}
              />
              {visualTopics.includes(visualTopic)&&
                <VisualLearning key={visualTopic} initialTopic={visualTopic}/>
              }
            </section>
          )}
        </div>
        <footer className="footer"><span>© 2026 Animus CS</span><span>Made for curious minds <Sparkles size={13}/></span></footer>
      </main>
    </div>
  );
}

export default App;
