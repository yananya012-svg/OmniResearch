import { useEffect, useState } from "react";
import {
  Orbit, LayoutDashboard, Search, MessageSquare, Files, Network,
  FileText, History, ArrowUpRight, Globe, Sparkles, ShieldCheck,
  Command, Menu, X, ArrowRight, Database, Layers
} from "lucide-react";
import "./Omni.css";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

const navigation = [
  { name: "Overview", icon: LayoutDashboard },
  { name: "New Research", icon: Search },
  { name: "AI Chat", icon: MessageSquare },
  { name: "Knowledge Base", icon: Files },
  { name: "Agent Activity", icon: Network },
  { name: "Reports", icon: FileText },
  { name: "History", icon: History },
];

const agents = [
  { name: "Planner", icon: Layers, role: "Research strategy" },
  { name: "Researcher", icon: Globe, role: "Web intelligence" },
  { name: "Document", icon: Database, role: "Knowledge retrieval" },
  { name: "Verifier", icon: ShieldCheck, role: "Evidence validation" },
  { name: "Writer", icon: FileText, role: "Report synthesis" },
];

const suggestions = [
  "Future of quantum computing",
  "Impact of AI on employment",
  "Sustainable energy innovations",
];

const upcoming = {
  "AI Chat": "Day 2 — Gemini-powered conversational assistant",
  "Knowledge Base": "Day 3 — PDF upload and RAG retrieval",
  "Agent Activity": "Day 4 — LangGraph multi-agent workflow",
  "Reports": "Day 5 — Research report generation",
};

function App() {
  const [active, setActive] = useState("Overview");
  const [topic, setTopic] = useState("");
  const [mode, setMode] = useState("deep");
  const [online, setOnline] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [history, setHistory] = useState(() => {
    try { return JSON.parse(localStorage.getItem("omni-history") || "[]"); }
    catch { return []; }
  });

  useEffect(() => {
    async function checkBackend() {
      try { const response = await fetch(`${API}/api/health`); setOnline(response.ok); }
      catch { setOnline(false); }
    }
    checkBackend();
    const timer = setInterval(checkBackend, 15000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => localStorage.setItem("omni-history", JSON.stringify(history)), [history]);

  function navigate(page) {
    setActive(page);
    setMobileMenu(false);
    setError("");
  }

  async function startResearch(event) {
    event.preventDefault();
    if (topic.trim().length < 3) { setError("Please enter a valid research topic."); return; }
    setLoading(true); setError(""); setResult(null);
    try {
      const response = await fetch(`${API}/api/research`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: topic.trim(), mode }),
      });
      if (!response.ok) throw new Error("Request failed");
      const data = await response.json();
      setResult(data);
      setHistory(previous => [{ ...data, date: new Date().toLocaleString() }, ...previous]);
      setOnline(true);
    } catch {
      setError("Cannot connect to backend. Make sure FastAPI is running.");
    } finally { setLoading(false); }
  }

  const showResearch = active === "Overview" || active === "New Research";

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-icon"><Orbit size={27} /></div>
          <div><h2>OmniResearch<span>.</span></h2><p>INTELLIGENCE SYSTEM</p></div>
          <button className="mobile-close" aria-label="Close menu" onClick={() => setMobileMenu(false)}><X size={20} /></button>
        </div>
        <button className="new-research" onClick={() => { navigate("New Research"); setTopic(""); setResult(null); }}>
          <Sparkles size={17} /> New investigation <ArrowUpRight size={16} />
        </button>
        <div className="nav-label">WORKSPACE / 01</div>
        <nav>
          {navigation.map(({ name, icon: Icon }) => (
            <button key={name} className={`nav-item ${active === name ? "active" : ""}`} onClick={() => navigate(name)}>
              <Icon size={18} /><span>{name}</span>{active === name && <span className="active-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="system-status">
            <span className={`status-dot ${online ? "online" : "offline"}`} />
            <div><strong>{online ? "Backend connected" : "Backend offline"}</strong><p>OMNI / SYSTEM 01</p></div>
          </div>
          <div className="profile"><div className="avatar">R</div><div><strong>Researcher</strong><p>Personal workspace</p></div></div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            <button className="mobile-toggle" aria-label="Open menu" onClick={() => setMobileMenu(true)}><Menu size={23} /></button>
            <span>Workspace</span><span>/</span><strong>{active}</strong>
          </div>
          <div className="version"><Command size={14} /> V.0.1 — FOUNDATION</div>
        </header>

        <div className="page-content">
          {showResearch && (
            <>
              <section className="hero">
                <div className="orbit-art" aria-hidden="true">
                  {Array.from({ length: 8 }, (_, index) => <span key={index} style={{ "--rotation": `${index * 22.5}deg` }} />)}
                  <div className="orbit-core" />
                </div>
                <div className="hero-content">
                  <div className="eyebrow"><span className="small-dot" /> THE NEXT FRONTIER OF RESEARCH</div>
                  <h1>Curiosity meets<br /><em>intelligence.</em></h1>
                  <p>Explore complex questions, uncover evidence, and transform information into meaningful intelligence.</p>
                </div>
              </section>

              <form className="research-box" onSubmit={startResearch}>
                <label htmlFor="topic">YOUR NEXT INVESTIGATION</label>
                <textarea id="topic" value={topic} onChange={event => setTopic(event.target.value)} placeholder="What would you like to investigate today?" maxLength={2000} required />
                <div className="research-controls">
                  <div className="mode-switch">
                    <button type="button" className={mode === "quick" ? "selected" : ""} onClick={() => setMode("quick")}><Sparkles size={15} /> Quick</button>
                    <button type="button" className={mode === "deep" ? "selected" : ""} onClick={() => setMode("deep")}><Globe size={15} /> Deep research</button>
                  </div>
                  <button className="primary-button" disabled={loading} type="submit">{loading ? "Connecting..." : "Start research"}<ArrowUpRight size={18} /></button>
                </div>
              </form>

              {error && <div className="error-message" role="alert">{error}</div>}
              {result && <section className="result-panel" role="status"><div className="eyebrow">REQUEST RECEIVED</div><h3>{result.topic}</h3><p>{result.message}</p><small>ID: {result.research_id}</small></section>}

              <div className="suggestions"><span>EXPLORE</span>{suggestions.map(item => <button key={item} onClick={() => setTopic(item)}>{item}<ArrowUpRight size={12} /></button>)}</div>

              <div className="section-heading"><div><div className="eyebrow">01 / CAPABILITIES</div><h2>Research without limits.</h2></div></div>
              <div className="feature-grid">
                <FeatureCard icon={Globe} number="01" title="Web intelligence" description="Explore relevant sources and discover evidence." day="DAY 4" onClick={() => navigate("New Research")} />
                <FeatureCard icon={Database} number="02" title="Knowledge engine" description="Retrieve insights from your own documents using RAG." day="DAY 3" onClick={() => navigate("Knowledge Base")} />
                <FeatureCard icon={Network} number="03" title="Agent collective" description="Specialized AI agents working together on research." day="DAY 4" onClick={() => navigate("Agent Activity")} />
              </div>
              <AgentPanel />
            </>
          )}

          {active === "History" && (
            <section className="inner-page"><div className="eyebrow">YOUR WORKSPACE</div><h1>Research history.</h1>
              {history.length === 0 ? <p>No research requests yet.</p> : history.map(item => (
                <div className="history-item" key={item.research_id}><FileText size={22} /><div><h3>{item.topic}</h3><p>{item.date} · {item.mode}</p></div><span className="planned-label">Preview</span></div>
              ))}
            </section>
          )}

          {upcoming[active] && (
            <section className="inner-page"><div className="eyebrow">MODULE / IN DEVELOPMENT</div><h1>{active}.</h1>
              <div className="placeholder-panel"><Orbit size={42} /><h2>Coming into focus.</h2><p>{upcoming[active]}</p></div>
              {active === "Agent Activity" && <AgentPanel />}
            </section>
          )}

          <footer><span>OMNIRESEARCH AI © 2026</span><span>BUILT FOR THE CURIOUS.</span></footer>
        </div>
      </main>
    </div>
  );
}

function FeatureCard({ icon: Icon, number, title, description, day, onClick }) {
  return <button className="feature-card" onClick={onClick}><div className="feature-top"><Icon size={25} /><span>{number} / {day}</span></div><h3>{title}</h3><p>{description}</p><div className="feature-bottom"><span>Explore module</span><ArrowRight size={17} /></div></button>;
}

function AgentPanel() {
  return <section className="agent-section"><div className="section-heading"><div><div className="eyebrow">02 / ARCHITECTURE</div><h2>Meet the collective.</h2></div><span className="planned-label">Planned agents</span></div><div className="agent-grid">
    {agents.map(({ name, icon: Icon, role }) => <div className="agent-card" key={name}><Icon size={23} /><h4>{name}</h4><p>{role}</p><small>DAY 4</small></div>)}
  </div></section>;
}

export default App;
