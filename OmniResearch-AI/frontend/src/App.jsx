import {useState, useEffect, useRef, useCallback} from "react";
import {Orbit, LayoutDashboard, Search, MessageSquare, Files, Network, FileText, History, ArrowUpRight, Globe, Sparkles, ShieldCheck, Menu, X, Database, Layers, UploadCloud, Send, Trash2, Download, ChevronDown, CheckCircle2, Clock, AlertCircle, BookOpen, Plus} from "lucide-react";
import {api, API, ApiError, downloadPdf} from "./api";
import "./App.css";

const pages = [
  ["Overview",LayoutDashboard],["New Research",Search],["AI Chat",MessageSquare],
  ["Knowledge Base",Files],["Agent Activity",Network],["Reports",FileText],["History",History]
];
const agents = [
  ["Planner Agent",Layers,"Research strategy"],["Web Research Agent",Globe,"Web evidence"],
  ["Document Agent",Database,"RAG retrieval"],["Verification Agent",ShieldCheck,"Claim assessment"],
  ["Report Writer Agent",FileText,"Research synthesis"]
];
const examples=["Impact of generative AI on software engineering","Sustainable energy storage technologies","How retrieval-augmented generation works"];
const formatDate = value => value ? new Date(value).toLocaleString() : "";
const activeJob = job => job && ["queued","running"].includes(job.status);

function Badge({status}){return <span className={"badge "+status}>{status}</span>}
function ErrorNotice({message}){return message?<div className="notice error" role="alert"><AlertCircle size={18}/>{message}</div>:null}
function Heading({kicker,title,description}){return <div className="page-heading"><div className="eyebrow">{kicker}</div><h1>{title}<i>.</i></h1>{description&&<p>{description}</p>}</div>}
function Empty({icon:Icon,title,description,action}){return <div className="empty"><Icon size={38}/><h2>{title}</h2><p>{description}</p>{action}</div>}

function SourceList({sources=[]}){
  if(!sources.length) return <p className="muted">No supporting sources returned.</p>;
  return <div className="source-list">{sources.map(s=><details className="source" key={s.id}>
    <summary><span className="source-number">{s.id}</span><span><b>{s.title}</b><small>{s.kind==="document"?"Document · p. "+s.page:"Web search excerpt"}</small></span><ChevronDown size={16}/></summary>
    {s.url&&/^https?:\/\//i.test(s.url)&&<a href={s.url} target="_blank" rel="noreferrer">Open original source <ArrowUpRight size={13}/></a>}
    <p className="excerpt">{s.excerpt}</p>
    {typeof s.distance==="number"&&<small className="muted">Vector distance: {s.distance} (lower is closer, not a confidence score)</small>}
  </details>)}</div>;
}

function Activity({job}){
  return <section className="section"><div className="section-head"><div><div className="eyebrow">THE ORCHESTRATION LAYER</div><h2>Agent collective.</h2></div>{job&&<Badge status={job.status}/>}</div>
    <div className="agent-grid">{agents.map(([name,Icon,role])=>{
      const current=job?.activity?.find(a=>a.agent===name);
      return <div className={"agent-card "+(current?.status==="running"?"working":"")} key={name}><Icon size={24}/><h3>{name}</h3><p>{role}</p><Badge status={current?.status||"idle"}/>{current&&<small>{current.detail}</small>}</div>
    })}</div>
    {job?.error&&<ErrorNotice message={job.error}/>}
  </section>;
}

function Report({job}){
  if(!job?.result)return null;
  const r=job.result;
  return <section className="report panel"><div className="section-head"><div><div className="eyebrow">RESEARCH REPORT</div><h2>{r.title}</h2><p className="muted">{formatDate(job.created_at)} · {job.mode} · {job.source_mode}</p></div><a className="button primary" href={API+"/api/research/"+job.id+"/pdf"} target="_blank" rel="noreferrer" download><Download size={17}/> PDF</a></div>
    <h3>Executive summary</h3><p className="long-text">{r.summary}</p>
    <div className="research-stats"><div><strong>{r.sources.length}</strong><span>Sources</span></div><div><strong>{r.claims.length}</strong><span>Claims assessed</span></div><div><strong>{r.claims.filter(c=>c.assessment==="supported").length}</strong><span>Model-assessed support</span></div></div>
    <h3>Evidence ledger</h3><p className="muted">Exact quotes are checked against retrieved excerpts. Support assessments come from the model, not independent verification.</p>
    {r.claims.length===0&&<p className="muted">No claims could be assessed.</p>}
    {r.claims.map((c,i)=><div className="claim" key={i}><Badge status={c.assessment}/><h4>{c.claim}</h4><p>{c.reason}</p>{c.evidence.map((e,j)=><blockquote key={j}><span>{e.source_id}</span> {e.quote}</blockquote>)}</div>)}
    <h3>Research queries</h3><ul>{r.queries.map((q,i)=><li key={i}>{q}</li>)}</ul>
    <h3>Limitations</h3><p className="muted">Web sources are search excerpts, not complete publications. AI can misinterpret evidence. Verify consequential claims yourself.</p><ul>{r.limitations.map((x,i)=><li key={i}>{x}</li>)}</ul>
    <h3>Source library</h3><SourceList sources={r.sources}/>
  </section>;
}

export default function App(){
  const [page,setPage]=useState("Overview");
  const [menu,setMenu]=useState(false);
  const [health,setHealth]=useState(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [topic,setTopic]=useState("");
  const [mode,setMode]=useState("deep");
  const [sourceMode,setSourceMode]=useState("both");
  const [docs,setDocs]=useState([]);
  const [jobs,setJobs]=useState([]);
  const [job,setJob]=useState(null);
  const [msgs,setMsgs]=useState([]);
  const [chatMode,setChatMode]=useState("general");
  const [question,setQuestion]=useState("");
  const [sending,setSending]=useState(false);
  const [starting,setStarting]=useState(false);
  const [uploading,setUploading]=useState(false);
  const [file,setFile]=useState(null);
  const [auth,setAuth]=useState(null);
  const [authError,setAuthError]=useState("");
  const [loginUsername,setLoginUsername]=useState("");
  const [loginPassword,setLoginPassword]=useState("");
  const uploadRef=useRef(null);
  const chatBottom=useRef(null);
  const selectedJobId=job?.id;

  function navigate(next){setPage(next);setMenu(false);setError("");setNotice("");}
  async function refresh(){
    const state=await api("/api/health");setHealth(state);
    const [d,j,m]=await Promise.all([api("/api/documents"),api("/api/research"),api("/api/chat")]);
    setDocs(d);setJobs(j);setMsgs(m);
    return j;
  }
  const checkSession=useCallback(async()=>{
    setAuthError("");
    try{
      setAuth(await api("/api/auth/me"));
    }catch(e){
      setAuth(false);
      if(e instanceof ApiError&&e.status===401)return;
      const missingSessionStore=e instanceof ApiError&&e.status===503&&e.message.includes("not configured");
      setAuthError(!missingSessionStore&&e instanceof ApiError&&(e.status===null||e.status>=500)
        ?"Backend temporarily unavailable. Your session could not be checked. Try again."
        :e.message);
    }
  },[]);
  useEffect(()=>{
    let cancelled=false;
    async function initial(){
      try{
        const state=await api("/api/health");
        const [d,j,m]=await Promise.all([api("/api/documents"),api("/api/research"),api("/api/chat")]);
        if(!cancelled){setHealth(state);setDocs(d);setJobs(j);setMsgs(m);setJob(previous=>previous||j[0]||null);}
      } catch {if(!cancelled)setHealth(null);}
    }
    initial();
    const t=setInterval(()=>api("/api/health").then(s=>!cancelled&&setHealth(s)).catch(()=>!cancelled&&setHealth(null)),15000);
    return()=>{cancelled=true;clearInterval(t);};
  },[]);
  useEffect(()=>{
    if(!selectedJobId||!activeJob(job))return;
    let cancelled=false;
    const timer=setInterval(async()=>{
      try{
        const value=await api("/api/research/"+selectedJobId);
        if(cancelled)return;
        setJob(value);
        setJobs(previous=>[value,...previous.filter(j=>j.id!==value.id)]);
      }catch(e){if(!cancelled)setError(e.message);}
    },1800);
    return()=>{cancelled=true;clearInterval(timer);};
  },[selectedJobId,job?.status]);
  useEffect(()=>{if(page==="AI Chat")chatBottom.current?.scrollIntoView({block:"nearest"});},[msgs,sending,page]);
  useEffect(()=>{checkSession();},[checkSession]);

  async function start(e){
    e.preventDefault();if(starting||activeJob(job))return;setStarting(true);setError("");setNotice("");
    try{
      const result=await api("/api/research",{method:"POST",body:JSON.stringify({topic:topic.trim(),mode,source_mode:sourceMode})});
      setJob(result);setJobs(previous=>[result,...previous]);navigate("Agent Activity");
    }catch(e){setError(e.message);}finally{setStarting(false);}
  }
  async function showJob(id){
    setError("");try{const result=await api("/api/research/"+id);setJob(result);navigate(result.status==="completed"?"Reports":"Agent Activity");}catch(e){setError(e.message);}
  }
  async function upload(e){
    e.preventDefault();if(!file||uploading)return;setUploading(true);setError("");setNotice("");
    const body=new FormData();body.append("file",file);
    try{
      const item=await api("/api/documents",{method:"POST",body});
      setDocs(previous=>[item,...previous]);setFile(null);if(uploadRef.current)uploadRef.current.value="";
      setNotice(item.name+" indexed into "+item.chunks+" chunks.");
    }catch(e){setError(e.message);}finally{setUploading(false);}
  }
  async function removeDoc(id){
    if(!window.confirm("Delete this document from the knowledge base? Past reports and chats keep their prior evidence."))return;
    setError("");try{await api("/api/documents/"+id,{method:"DELETE"});setDocs(previous=>previous.filter(d=>d.id!==id));}catch(e){setError(e.message);}
  }
  async function send(e){
    e.preventDefault();const text=question.trim();if(text.length<3||sending)return;
    setSending(true);setError("");setQuestion("");
    const optimistic={role:"user",content:text,sources:[],id:"sending-"+Date.now()};
    setMsgs(previous=>[...previous,optimistic]);
    try{await api("/api/chat",{method:"POST",body:JSON.stringify({message:text,mode:chatMode})});setMsgs(await api("/api/chat"));}
    catch(e){setError(e.message);setMsgs(previous=>previous.filter(m=>m.id!==optimistic.id));setQuestion(text);}
    finally{setSending(false);}
  }
  async function clearChat(){
    if(sending||!window.confirm("Clear the saved conversation?"))return;
    try{await api("/api/chat",{method:"DELETE"});setMsgs([]);setError("");}catch(e){setError(e.message);}
  }
  async function reload(){try{await refresh();setNotice("Workspace refreshed.");setError("");}catch(e){setError(e.message);}
  }
  async function login(e){
    e.preventDefault();setError("");setAuthError("");
    try{
      const result=await api("/api/auth/login",{method:"POST",body:JSON.stringify({username:loginUsername,password:loginPassword})});
      setAuth(result);setLoginPassword("");await refresh();
    }catch(e){setError(e.message);}
  }
  async function logout(){
    try{await api("/api/auth/logout",{method:"POST"});setAuth(false);setMsgs([]);setJobs([]);setDocs([]);}
    catch(e){setError(e.message);}
  }
  const searchPage=page==="Overview"||page==="New Research";
  if(auth===null) return <div className="login-shell"><div className="login-card"><Orbit size={36}/><h1>OmniResearch<i>.</i></h1><p>Checking secure session…</p></div></div>;
  if(auth===false) return <div className="login-shell"><form className="login-card" onSubmit={login}><Orbit size={36}/><div className="eyebrow">SECURE WORKSPACE</div><h1>OmniResearch<i>.</i></h1><p>Sign in to access research and AI tools.</p><ErrorNotice message={authError||error}/>{authError&&<button className="button subtle" type="button" onClick={checkSession}>Retry session check</button>}<label>Username<input value={loginUsername} onChange={e=>setLoginUsername(e.target.value)} autoComplete="username" required/></label><label>Password<input type="password" value={loginPassword} onChange={e=>setLoginPassword(e.target.value)} autoComplete="current-password" required/></label><button className="button primary" type="submit">Sign in <ArrowUpRight size={17}/></button></form></div>;
  return <div className="app-shell">
    {menu&&<button className="backdrop" onClick={()=>setMenu(false)} aria-label="Close sidebar"/>}
    <aside className={"sidebar "+(menu?"open":"")}>
      <div className="brand"><div className="brand-mark"><Orbit size={28}/></div><div><b>OmniResearch<i>.</i></b><small>AI INTELLIGENCE</small></div><button className="icon-button mobile-close" onClick={()=>setMenu(false)} aria-label="Close navigation"><X/></button></div>
      <button className="button primary new-investigation" onClick={()=>{navigate("New Research");setTopic("");}}><Plus size={18}/> New investigation</button>
      <div className="nav-label">Workspace</div>
      <nav>{pages.map(([name,Icon])=><button key={name} className={"nav-link "+(page===name?"active":"")} onClick={()=>navigate(name)} aria-current={page===name?"page":undefined}><Icon size={18}/>{name}<span/></button>)}</nav>
      <div className="side-bottom"><div className="status"><span className={"dot "+(health?"online":"")}/><div><b>{health?"Backend connected":"Backend offline"}</b><small>{health?.gemini_configured?"Gemini configured":"Gemini key not configured"}<br/>{health?.web_configured?"Web search configured":"Web search key not configured"}</small></div></div><button className="button subtle" onClick={reload}>Refresh workspace</button><button className="button subtle" onClick={logout}>Sign out</button></div>
    </aside>
    <main><header className="topbar"><div><button className="icon-button mobile-toggle" aria-label="Open navigation" onClick={()=>setMenu(true)}><Menu/></button><span>Workspace</span><span>/</span><strong>{page}</strong></div><span className="system-tag"><span className="dot online"/> Evidence-first AI</span></header>
    <div className="content">
      <ErrorNotice message={error}/>{notice&&<div className="notice success" role="status"><CheckCircle2 size={18}/>{notice}</div>}
      {searchPage&&<>
        <section className="hero"><div className="orbital" aria-hidden="true">{Array.from({length:9},(_,i)=><span key={i} style={{"--angle":i*20+"deg"}}/>)}<b/></div><div className="hero-copy"><div className="eyebrow"><span className="dot online"/> MULTI-AGENT RESEARCH WORKSPACE</div><h1>Curiosity meets<br/><i>intelligence.</i></h1><p>Ask a complex question. Explore the web and your own documents. Follow five specialized agents from search to evidence-backed synthesis.</p></div></section>
        <form className="research-box panel" onSubmit={start}><label className="eyebrow" htmlFor="topic">YOUR NEXT INVESTIGATION</label><textarea id="topic" value={topic} onChange={e=>setTopic(e.target.value)} placeholder="What would you like to investigate today?" required minLength={3} maxLength={1000}/>
          <div className="research-controls"><div className="controls-left"><div className="segmented"><button type="button" className={mode==="quick"?"selected":""} onClick={()=>setMode("quick")}><Sparkles size={15}/> Quick</button><button type="button" className={mode==="deep"?"selected":""} onClick={()=>setMode("deep")}><Globe size={15}/> Deep</button></div><select aria-label="Research sources" value={sourceMode} onChange={e=>setSourceMode(e.target.value)}><option value="both">Web + documents</option><option value="web">Web only</option><option value="documents">Documents only</option></select></div><button className="button primary" type="submit" disabled={starting||activeJob(job)||topic.trim().length<3}>{starting?"Starting…":activeJob(job)?"Research running…":"Start research"}<ArrowUpRight size={18}/></button></div>
        </form>
        <div className="suggestions"><span>TRY A TOPIC</span>{examples.map(item=><button key={item} onClick={()=>setTopic(item)}>{item}<ArrowUpRight size={12}/></button>)}</div>
        <div className="section-head"><div><div className="eyebrow">EXPLORE</div><h2>Your research toolkit.</h2></div></div>
        <div className="feature-grid">{[[MessageSquare,"AI conversation","Ask questions or explore grounded answers from your files.","AI Chat"],[Database,"Knowledge engine","Index PDFs, retrieve semantic passages, and see page citations.","Knowledge Base"],[Network,"Agent collective","Follow the real workflow from planner to report writer.","Agent Activity"]].map(([Icon,title,description,dest])=><button className="feature-card" key={dest} onClick={()=>navigate(dest)}><Icon size={28}/><h3>{title}</h3><p>{description}</p><span>Open module <ArrowUpRight size={16}/></span></button>)}</div>
        <Activity job={job}/>
      </>}
      {page==="Knowledge Base"&&<>
        <Heading kicker="DOCUMENT RAG" title="Knowledge base" description="Bring your own evidence. Documents are split into passages and indexed in a persistent vector database."/>
        <form className="upload panel" onSubmit={upload}><UploadCloud size={35}/><h2>Index a document.</h2><p>PDF or UTF-8 TXT · 10 MB max · text-based files only.</p><label className="file-input"><input ref={uploadRef} type="file" accept=".pdf,.txt" onChange={e=>setFile(e.target.files?.[0]||null)} disabled={uploading}/></label><button className="button primary" type="submit" disabled={!file||uploading}>{uploading?"Extracting & embedding…":"Upload & index"}</button><small>First upload may download an embedding model. Uploaded excerpts can be sent to Gemini when you request AI analysis; avoid confidential files.</small></form>
        <div className="section-head"><div><h2>Indexed documents.</h2><p className="muted">{docs.length} documents</p></div><button className="button subtle" onClick={()=>{setChatMode("documents");navigate("AI Chat");}}>Ask documents <ArrowUpRight size={16}/></button></div>
        {docs.length?docs.map(d=><div className="list-item" key={d.id}><FileText/><div><b>{d.name}</b><small>{d.pages} pages · {d.chunks} chunks · {formatDate(d.created_at)}</small></div><button className="icon-button danger" aria-label={"Delete "+d.name} onClick={()=>removeDoc(d.id)}><Trash2 size={18}/></button></div>):<Empty icon={BookOpen} title="No documents yet." description="Start by uploading a PDF or the included sample TXT file."/>}
      </>}
      {page==="AI Chat"&&<>
        <Heading kicker="CONVERSATIONAL AI" title="Ask Omni" description="General mode uses Gemini; Documents mode retrieves evidence from your knowledge base."/>
        <section className="chat panel"><header className="chat-top"><div className="segmented"><button className={chatMode==="general"?"selected":""} onClick={()=>setChatMode("general")} type="button" disabled={sending}>General</button><button className={chatMode==="documents"?"selected":""} onClick={()=>setChatMode("documents")} type="button" disabled={sending}>Document RAG</button></div><button className="icon-button danger" onClick={clearChat} disabled={sending} aria-label="Clear chat"><Trash2 size={18}/></button></header><div className="chat-messages">
        {!msgs.length&&<Empty icon={Orbit} title="What are you curious about?" description={chatMode==="documents"?"Ask something that can be answered from your indexed files.":"Ask a question to start your conversation."}/>}
        {msgs.map(m=><article className={"message "+m.role} key={m.id}><span className="message-label">{m.role==="user"?"YOU":"OMNI / AI"}</span><p className="long-text">{m.content}</p>{m.sources?.length>0&&<SourceList sources={m.sources}/>}</article>)}
        {sending&&<div className="message assistant"><span className="message-label">OMNI / AI</span><p>Preparing a response…</p></div>}<div ref={chatBottom}/></div><form className="chat-input" onSubmit={send}><label className="sr-only" htmlFor="question">Your question</label><textarea id="question" value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ask a question…" maxLength={2000}/><button className="button primary" type="submit" aria-label="Send message" disabled={sending||question.trim().length<3}><Send size={19}/></button></form></section>
      </>}
      {page==="Agent Activity"&&<>
        <Heading kicker="LANGGRAPH WORKFLOW" title="Agent activity" description="The status below is recorded by the actual backend when a workflow node starts, completes or fails."/>
        {job?<><div className="panel job-header"><div><h2>{job.topic}</h2><small className="muted">{job.id} · {job.source_mode}</small></div><Badge status={job.status}/></div><Activity job={job}/>{job.result&&<button className="button primary" onClick={()=>navigate("Reports")}>View report <ArrowUpRight size={16}/></button>}<Report job={job}/></>:<Empty icon={Network} title="No active investigation." description="Start a new research job to see agent activity." action={<button className="button primary" onClick={()=>navigate("New Research")}>New research</button>}/>}
      </>}
      {page==="Reports"&&<>
        <Heading kicker="EVIDENCE & SYNTHESIS" title="Research reports" description="Review completed reports, source excerpts and claim-level citations."/>
        {job?.status==="completed"&&<Report job={job}/>}
        <div className="section-head"><h2>Completed investigations.</h2></div>
        {jobs.filter(j=>j.status==="completed").map(j=><button className="list-item selectable" key={j.id} onClick={()=>showJob(j.id)}><FileText/><div><b>{j.topic}</b><small>{formatDate(j.created_at)}</small></div><Badge status={j.status}/><ArrowUpRight size={16}/></button>)}
        {!jobs.some(j=>j.status==="completed")&&<Empty icon={FileText} title="No reports yet." description="Complete a research investigation to generate a PDF."/>}
      </>}
      {page==="History"&&<>
        <Heading kicker="PERSISTENT WORKSPACE" title="Research history" description="Open past or running jobs. The most recent 50 investigations are listed."/>
        {jobs.length?jobs.map(j=><button className="list-item selectable" key={j.id} onClick={()=>showJob(j.id)}><Clock/><div><b>{j.topic}</b><small>{formatDate(j.created_at)} · {j.mode}</small></div><Badge status={j.status}/><ArrowUpRight size={16}/></button>):<Empty icon={History} title="No investigations yet." description="Your research history will appear here."/>}
      </>}
      <footer><span>OmniResearch AI</span><span>Local workspace · AI outputs require review</span></footer>
    </div></main>
  </div>;
}
