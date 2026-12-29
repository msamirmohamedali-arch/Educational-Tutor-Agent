
import { useState, useEffect } from "react";
import {
  BookOpen, LayoutDashboard, MessageCircle, Brain, Trophy,
  Settings, Search, Bell, Send, Plus, ChevronRight,
  Code2, Target, Clock, TrendingUp, Menu, X, Sparkles,
  CheckCircle2, Circle, ArrowRight, RotateCcw, GraduationCap,
  Network, BarChart3, Layers, Zap
} from "lucide-react";
import "./index.css";

const API = "http://localhost:8000/api/v1";
const STUDENT = "s_001";

const topics = [
  { id: "sorting", name: "Sorting Algorithms", icon: Layers },
  { id: "graph_traversal", name: "Graph Traversal", icon: Network },
  { id: "gradient_descent", name: "Gradient Descent", icon: TrendingUp }
];

const demoProgress = {
  student_id: STUDENT,
  topics: [
    { topic: "sorting", mastery: 0.62, attempts: 8 },
    { topic: "graph_traversal", mastery: 0.35, attempts: 4 },
    { topic: "gradient_descent", mastery: 0.78, attempts: 12 }
  ],
  top_misconceptions: [
    { tag: "wrong_pass_count", count: 3 }
  ]
};

function App() {
  const [page, setPage] = useState("dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! I'm Animus, your AI study companion. What Computer Science concept would you like to explore today?"
    }
  ]);
  const [message, setMessage] = useState("");
  const [topic, setTopic] = useState("sorting");
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(demoProgress);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [results, setResults] = useState({});
  const [difficulty, setDifficulty] = useState("easy");
  const [quizLoading, setQuizLoading] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);

  useEffect(() => {
    fetch(`${API}/students/${STUDENT}/progress`)
      .then(r => {
        if (!r.ok) throw new Error("API unavailable");
        return r.json();
      })
      .then(data => {
        setProgress(data);
        setApiOnline(true);
      })
      .catch(() => setApiOnline(false));
  }, []);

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
          topic: topic || null,
          message: current
        })
      });

      if (!response.ok) throw new Error("API unavailable");
      const data = await response.json();
      setMessages(prev => [...prev, {
        role: "assistant",
        text: data.answer,
        sources: data.sources
      }]);
    } catch {
      setMessages(prev => [...prev, {
        role: "assistant",
        text: "I'm currently in demo mode because the backend isn't connected yet. Once the FastAPI server is running, I'll answer using your course materials. Your question was: " + current
      }]);
    } finally {
      setLoading(false);
    }
  };

  const generateQuiz = async () => {
    setQuizLoading(true);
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
      if (!response.ok) throw new Error("API unavailable");
      const data = await response.json();
      setQuestions(data.questions);
      setApiOnline(true);
    } catch {
      setQuestions([
        {
          question_id: "demo_1",
          topic: "sorting",
          subtopic: "bubble_sort",
          difficulty,
          type: "mcq",
          prompt: "What is the main purpose of the Bubble Sort algorithm?",
          options: [
            "To repeatedly swap adjacent elements that are in the wrong order",
            "To divide an array into smaller halves",
            "To find the shortest path in a graph",
            "To select a random pivot"
          ]
        },
        {
          question_id: "demo_2",
          topic: "sorting",
          subtopic: "complexity",
          difficulty,
          type: "mcq",
          prompt: "What is the average time complexity of Bubble Sort?",
          options: ["O(n)", "O(n log n)", "O(n²)", "O(log n)"]
        },
        {
          question_id: "demo_3",
          topic: "sorting",
          subtopic: "stability",
          difficulty,
          type: "mcq",
          prompt: "Is Bubble Sort a stable sorting algorithm?",
          options: ["Yes", "No"]
        }
      ]);
    } finally {
      setQuizLoading(false);
    }
  };

  const submitQuiz = async () => {
    const newResults = {};
    for (const q of questions) {
      if (!answers[q.question_id]) continue;
      try {
        const response = await fetch(`${API}/quiz/submit`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            student_id: STUDENT,
            question_id: q.question_id,
            answer: answers[q.question_id]
          })
        });
        if (!response.ok) throw new Error();
        newResults[q.question_id] = await response.json();
      } catch {
        newResults[q.question_id] = {
          score: 0,
          max_score: 10,
          feedback: "Demo mode: connect the backend to receive your actual grade and feedback."
        };
      }
    }
    setResults(newResults);
  };

  const mastery = progress.topics || [];
  const average = mastery.length
    ? Math.round(mastery.reduce((sum, t) => sum + t.mastery, 0) / mastery.length * 100)
    : 0;

  const nav = [
    { id: "dashboard", label: "Overview", icon: LayoutDashboard },
    { id: "chat", label: "AI Tutor", icon: MessageCircle },
    { id: "quiz", label: "Practice & Quizzes", icon: Brain },
    { id: "progress", label: "My Progress", icon: BarChart3 },
    { id: "visuals", label: "Visual Learning", icon: Layers }
  ];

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
              <span/> {apiOnline ? "Connected" : "Demo mode"}
            </div>
            <button className="icon-button"><Bell size={19}/></button>
            <div className="top-avatar">S</div>
          </div>
        </header>

        <div className="page-content">
          {page === "dashboard" && (
            <>
              <section className="welcome-row">
                <div>
                  <div className="eyebrow"><Sparkles size={14}/> YOUR LEARNING SPACE</div>
                  <h1>Welcome back, <span>Student!</span></h1>
                  <p>Ready to turn today's curiosity into knowledge?</p>
                </div>
                <button className="primary-button" onClick={() => go("chat")}><MessageCircle size={17}/> Ask your tutor</button>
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
                <div className="stat-card"><div className="stat-icon purple"><Target/></div><span>Overall mastery</span><strong>{average}%</strong><small>Across your topics</small></div>
                <div className="stat-card"><div className="stat-icon blue"><BookOpen/></div><span>Topics explored</span><strong>{mastery.length}</strong><small>Learning areas</small></div>
                <div className="stat-card"><div className="stat-icon green"><Trophy/></div><span>Total attempts</span><strong>{mastery.reduce((s,t)=>s+t.attempts,0)}</strong><small>Keep it up!</small></div>
                <div className="stat-card"><div className="stat-icon orange"><TrendingUp/></div><span>Learning status</span><strong className="status-text">Growing</strong><small>One step at a time</small></div>
              </section>

              <section className="dashboard-grid">
                <div className="panel topic-panel">
                  <div className="panel-heading"><div><h3>Your learning topics</h3><p>Track your mastery across subjects</p></div><button className="text-button" onClick={() => go("progress")}>View all <ArrowRight size={15}/></button></div>
                  {topics.map(t => {
                    const item = mastery.find(m => m.topic === t.id);
                    const value = Math.round((item?.mastery || 0)*100);
                    const Icon = t.icon;
                    return <div className="topic-row" key={t.id}>
                      <div className="topic-icon"><Icon size={20}/></div>
                      <div className="topic-info"><strong>{t.name}</strong><small>{item?.attempts || 0} practice attempts</small><div className="progress-track"><div style={{width: `${value}%`}}/></div></div>
                      <strong className="topic-percent">{value}%</strong>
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

          {page === "chat" && (
            <section className="chat-layout">
              <div className="section-heading"><div className="eyebrow"><Sparkles size={14}/> AI LEARNING ASSISTANT</div><h1>Chat with <span>Animus</span></h1><p>Your personal Computer Science tutor, ready to help.</p></div>
              <div className="chat-panel">
                <div className="chat-header"><div className="bot-avatar"><Brain/></div><div><strong>Animus AI Tutor</strong><small><span className="live-dot"/> Your learning companion</small></div><span className="chat-badge">CS EXPERT</span></div>
                <div className="chat-messages">
                  {messages.map((m,i)=><div className={`message-row ${m.role}`} key={i}><div className="message-avatar">{m.role === "assistant" ? <Brain size={17}/> : "S"}</div><div className="message-bubble"><small>{m.role === "assistant" ? "ANIMUS" : "YOU"}</small><p>{m.text}</p>{m.sources?.length > 0 && <small>Sources: {m.sources.map(s=>`${s.doc}, p.${s.page}`).join(" · ")}</small>}</div></div>)}
                  {loading && <div className="typing">Animus is thinking...</div>}
                </div>
                <div className="chat-controls"><label>Topic</label><select value={topic} onChange={e=>setTopic(e.target.value)}>{topics.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
                <form className="chat-input" onSubmit={e=>{e.preventDefault();sendMessage();}}><input value={message} onChange={e=>setMessage(e.target.value)} placeholder="Ask anything about Computer Science..." /><button disabled={loading || !message.trim()}><Send size={18}/></button></form>
                <div className="chat-disclaimer">Animus can make mistakes. Verify important information with your course materials.</div>
              </div>
            </section>
          )}

          {page === "quiz" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><Brain size={14}/> KNOWLEDGE CHECK</div><h1>Practice & <span>Quizzes</span></h1><p>Challenge yourself and strengthen your understanding.</p></div>
              <div className="panel quiz-settings">
                <div><label>Choose a topic</label><select value={topic} onChange={e=>setTopic(e.target.value)}>{topics.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
                <div><label>Difficulty</label><select value={difficulty} onChange={e=>setDifficulty(e.target.value)}><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></div>
                <button className="primary-button" onClick={generateQuiz} disabled={quizLoading}>{quizLoading ? "Generating..." : <><Sparkles size={17}/> Generate quiz</>}</button>
              </div>
              {questions.length === 0 && <div className="empty-quiz"><div className="empty-icon"><Brain size={35}/></div><h3>Ready to test your knowledge?</h3><p>Select a topic and difficulty, then generate your personalized quiz.</p></div>}
              {questions.map((q,i)=><div className="panel question-card" key={q.question_id}><div className="question-meta"><span>QUESTION {i+1} OF {questions.length}</span><span className="difficulty">{q.difficulty}</span></div><h3>{q.prompt}</h3>{q.options?.map((option,j)=><button key={j} className={`answer-option ${answers[q.question_id]===option?"selected":""}`} onClick={()=>setAnswers(prev=>({...prev,[q.question_id]:option}))}><span>{String.fromCharCode(65+j)}</span>{option}{answers[q.question_id]===option && <CheckCircle2 size={18}/>}</button>)}{results[q.question_id] && <div className="feedback-box"><strong>Score: {results[q.question_id].score}/{results[q.question_id].max_score}</strong><p>{results[q.question_id].feedback}</p></div>}</div>)}
              {questions.length>0 && <button className="primary-button submit-quiz" onClick={submitQuiz} disabled={Object.keys(answers).length!==questions.length}>Submit answers <ArrowRight size={17}/></button>}
            </section>
          )}

          {page === "progress" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><TrendingUp size={14}/> YOUR ACHIEVEMENTS</div><h1>My <span>Progress</span></h1><p>Understand your strengths and discover where to improve.</p></div>
              <div className="stats-grid">
                <div className="stat-card"><div className="stat-icon purple"><Target/></div><span>Average mastery</span><strong>{average}%</strong><small>Across all topics</small></div>
                <div className="stat-card"><div className="stat-icon blue"><BookOpen/></div><span>Topics tracked</span><strong>{mastery.length}</strong><small>Active subjects</small></div>
                <div className="stat-card"><div className="stat-icon green"><Trophy/></div><span>Total attempts</span><strong>{mastery.reduce((s,t)=>s+t.attempts,0)}</strong><small>Practice sessions</small></div>
              </div>
              <div className="panel progress-panel"><div className="panel-heading"><div><h3>Topic mastery</h3><p>Your understanding by subject</p></div></div>
                {topics.map(t=>{const item=mastery.find(m=>m.topic===t.id);const val=Math.round((item?.mastery||0)*100);return <div className="mastery-row" key={t.id}><div className="mastery-label"><strong>{t.name}</strong><strong>{val}%</strong></div><div className="progress-track large"><div style={{width:`${val}%`}}/></div><small>{item?.attempts||0} attempts recorded</small></div>;})}
              </div>
              <div className="panel misconceptions"><div className="panel-heading"><div><h3>Areas to review</h3><p>Common misconceptions identified from your attempts</p></div></div>{(progress.top_misconceptions||[]).length ? progress.top_misconceptions.map((m,i)=><div className="misconception-row" key={i}><div><Target size={17}/><strong>{m.tag.replaceAll("_"," ")}</strong></div><span>{m.count} occurrences</span></div>) : <p className="muted">No misconception data available yet. Keep practicing!</p>}</div>
            </section>
          )}

          {page === "visuals" && (
            <section>
              <div className="section-heading"><div className="eyebrow"><Layers size={14}/> LEARN BY SEEING</div><h1>Visual <span>Learning</span></h1><p>Interactive visualizations will bring Computer Science concepts to life.</p></div>
              <div className="visual-hero"><div className="visual-art"><div className="visual-node">01</div><div className="visual-line"/><div className="visual-node active-node">02</div><div className="visual-line"/><div className="visual-node">03</div></div><div className="eyebrow">COMING SOON</div><h2>See algorithms <span>in action.</span></h2><p>We're preparing step-by-step visual explanations to help you understand how algorithms work, not just memorize them.</p></div>
              <div className="visual-topic-grid">{topics.map(t=>{const Icon=t.icon;return <div className="panel visual-topic" key={t.id}><div className="topic-icon"><Icon/></div><h3>{t.name}</h3><p>Interactive learning experience coming soon.</p><span className="coming-label"><Clock size={13}/> In development</span></div>;})}</div>
            </section>
          )}
        </div>
        <footer className="footer"><span>© 2026 Animus CS</span><span>Made for curious minds <Sparkles size={13}/></span></footer>
      </main>
    </div>
  );
}

export default App;
