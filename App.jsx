import React, { useState, useEffect, useMemo, useRef } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, PieChart, Pie, Cell, Legend
} from "recharts";
import {
  ShieldAlert, Bug, Gauge, History as HistoryIcon, ChevronDown, ChevronRight,
  Play, Download, FileCode2, TriangleAlert, Info, CircleCheck, Sparkles, X,
  Upload, FolderUp, WifiOff
} from "lucide-react";
import * as api from "./api";

/* ---------------------------------------------------------------------- */
const SEV = {
  critical: { label: "Critical", color: "#E14B4B", bg: "rgba(225,75,75,0.12)" },
  high:     { label: "High",     color: "#E88A3C", bg: "rgba(232,138,60,0.12)" },
  medium:   { label: "Medium",   color: "#D8B23C", bg: "rgba(216,178,60,0.12)" },
  low:      { label: "Low",      color: "#5B9FD8", bg: "rgba(91,159,216,0.12)" },
  info:     { label: "Info",     color: "#7A8497", bg: "rgba(122,132,151,0.12)" },
};
const SEV_WEIGHT = { critical: 25, high: 15, medium: 8, low: 3, info: 1 };
const CAT = {
  security: { label: "Security", icon: ShieldAlert },
  bug:      { label: "Bug",      icon: Bug },
  quality:  { label: "Quality",  icon: Gauge },
};

const EXAMPLES = {
  python: `import os
import pickle

password = "admin123"

def get_user(username):
    query = "SELECT * FROM users WHERE username='" + username + "'"
    cursor.execute(query)
    return cursor.fetchone()

def load_settings(path):
    data = open(path).read()
    settings = pickle.loads(data)
    return settings

def process(items):
    total = 0
    unused_flag = True
    for i in range(len(items)):
        if items[i] > 0:
            total = total + items[i]
        else:
            continue
            print("skipped")
    return total

def run_forever():
    while True:
        x = 1

try:
    process([])
except:
    pass
`,
  javascript: `const password = "supersecret123";

function renderComment(comment) {
  document.getElementById("out").innerHTML = comment;
}

function search(term) {
  const query = "SELECT * FROM items WHERE name = '" + term + "'";
  db.query(query);
}

function calc(a, b) {
  if (a == null) {
    return 0;
  }
  return a + b;
  console.log("done");
}

function loop() {
  while (1) {
    var x = 1;
  }
}

let sessionToken = Math.random().toString(36);
`,
  java: `import java.security.MessageDigest;

public class UserService {
    String password = "admin123";

    public void login(String user, String pass) throws Exception {
        String query = "SELECT * FROM users WHERE user='" + user + "'";
        stmt.executeQuery(query);
    }

    public String hash(String input) throws Exception {
        MessageDigest md = MessageDigest.getInstance("MD5");
        return new String(md.digest(input.getBytes()));
    }

    public void run(String cmd) throws Exception {
        Runtime.getRuntime().exec(cmd);
    }
}
`,
  c: `#include <stdio.h>
#include <string.h>

char password[] = "admin123";

void copy_input(char *input) {
    char buffer[16];
    strcpy(buffer, input);
    printf(buffer);
}

void run_command(char *cmd) {
    system(cmd);
}

int main() {
    int unused_var = 5;
    while (1) {
        int x = 1;
    }
    return 0;
}
`,
  cpp: `#include <iostream>
#include <cstdlib>
using namespace std;

string password = "admin123";

void runCmd(string cmd) {
    system(cmd.c_str());
}

int* leak() {
    int* data = new int[100];
    return data;
}

int main() {
    int unusedVar = 10;
    while (true) {
        int x = 1;
    }
    return 0;
}
`,
};

const LANG_META = {
  python:     { label: "Python",     ext: ".py" },
  javascript: { label: "JavaScript", ext: ".js" },
  java:       { label: "Java",       ext: ".java" },
  c:          { label: "C",          ext: ".c" },
  cpp:        { label: "C++",        ext: ".cpp" },
};

/* ---------------------------------------------------------------------- */
const SevIcon = ({ sev, size = 14 }) => {
  const Icon = sev === "critical" || sev === "high" ? TriangleAlert : Info;
  return <Icon size={size} color={SEV[sev].color} strokeWidth={2.2} />;
};

function ScoreRing({ score }) {
  const r = 54;
  const c = 2 * Math.PI * r;
  const pct = score / 100;
  const color = score >= 80 ? "#5FB1A0" : score >= 60 ? "#D8B23C" : score >= 40 ? "#E88A3C" : "#E14B4B";
  return (
    <div className="relative" style={{ width: 132, height: 132 }}>
      <svg width="132" height="132" viewBox="0 0 132 132">
        <circle cx="66" cy="66" r={r} fill="none" stroke="#242A33" strokeWidth="10" />
        <circle
          cx="66" cy="66" r={r} fill="none" stroke={color} strokeWidth="10"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} strokeLinecap="round"
          transform="rotate(-90 66 66)" style={{ transition: "stroke-dashoffset 1s ease" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-bold" style={{ color, fontFamily: "'JetBrains Mono', monospace" }}>{score}</span>
        <span className="text-xs text-slate-500" style={{ fontFamily: "'JetBrains Mono', monospace" }}>/ 100</span>
      </div>
    </div>
  );
}

function SubScoreBar({ label, value }) {
  const pct = (value / 10) * 100;
  const color = value >= 8 ? "#5FB1A0" : value >= 6 ? "#D8B23C" : "#E14B4B";
  return (
    <div className="mb-3">
      <div className="flex justify-between mb-1">
        <span className="text-xs text-slate-400">{label}</span>
        <span className="text-xs" style={{ fontFamily: "'JetBrains Mono', monospace", color }}>{value}/10</span>
      </div>
      <div className="h-1.5 rounded-full bg-[#242A33] overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: color, transition: "width 0.8s ease" }} />
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------------- */
export default function App() {
  const [tab, setTab] = useState("editor");
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState(EXAMPLES.python);
  const [filename, setFilename] = useState("untitled.py");
  const [result, setResult] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState(null);
  const [expandedIssue, setExpandedIssue] = useState(null);
  const [severityFilter, setSeverityFilter] = useState("all");
  const [history, setHistory] = useState([]);
  const [apiOnline, setApiOnline] = useState(true);
  const codeRef = useRef(null);
  const fileInputRef = useRef(null);
  const batchInputRef = useRef(null);

  useEffect(() => {
    api.checkHealth().then(setApiOnline);
    refreshHistory();
  }, []);

  const refreshHistory = () => {
    api.getHistory().then(setHistory).catch(() => setApiOnline(false));
  };

  const runAnalysis = async () => {
    setScanning(true);
    setError(null);
    setExpandedIssue(null);
    try {
      const r = await api.analyzeCode(code, language, filename);
      setResult(r);
      setTab("report");
      refreshHistory();
      setApiOnline(true);
    } catch (e) {
      setError(e.message);
      setApiOnline(false);
    } finally {
      setScanning(false);
    }
  };

  const loadExample = (lang) => {
    setLanguage(lang);
    setCode(EXAMPLES[lang]);
    setFilename(`untitled${LANG_META[lang].ext}`);
    setResult(null);
  };

  const onUploadFile = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const ext = "." + file.name.split(".").pop();
    const langEntry = Object.entries(LANG_META).find(([, m]) => m.ext === ext);
    if (langEntry) setLanguage(langEntry[0]);
    setFilename(file.name);
    const reader = new FileReader();
    reader.onload = (ev) => { setCode(ev.target.result); setResult(null); };
    reader.readAsText(file);
    e.target.value = "";
  };

  const [batchResults, setBatchResults] = useState(null);
  const onUploadProject = async (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    setScanning(true);
    try {
      const r = await api.analyzeBatch(files);
      setBatchResults(r);
      refreshHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setScanning(false);
      e.target.value = "";
    }
  };

  const loadHistoryEntry = async (id) => {
    const r = await api.getHistoryDetail(id);
    setResult(r);
    setLanguage(r.language);
    setTab("report");
  };

  const filteredIssues = useMemo(() => {
    if (!result) return [];
    if (severityFilter === "all") return result.issues;
    return result.issues.filter((i) => i.severity === severityFilter);
  }, [result, severityFilter]);

  const codeLines = code.split("\n");
  const issueLineMap = useMemo(() => {
    const map = {};
    (result?.issues || []).forEach((iss) => {
      if (!map[iss.line] || SEV_WEIGHT[iss.severity] > SEV_WEIGHT[map[iss.line].severity]) map[iss.line] = iss;
    });
    return map;
  }, [result]);

  return (
    <div className="min-h-screen w-full" style={{ background: "#0E1116", fontFamily: "'Inter', sans-serif" }}>
      {/* HEADER */}
      <header className="border-b border-[#1E242C] px-6 py-4 flex items-center justify-between sticky top-0 z-20" style={{ background: "#0E1116" }}>
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded flex items-center justify-center" style={{ background: "#5FB1A0" }}>
            <FileCode2 size={18} color="#0E1116" strokeWidth={2.5} />
          </div>
          <div>
            <h1 className="text-white font-semibold text-base leading-none">CodeScope</h1>
            <p className="text-[10px] text-slate-500 mt-0.5 tracking-wide" style={{ fontFamily: "'JetBrains Mono', monospace" }}>STATIC + AST + AI CODE DIAGNOSTICS</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {!apiOnline && (
            <span className="flex items-center gap-1.5 text-[11px] px-2 py-1 rounded" style={{ color: "#E88A3C", background: "rgba(232,138,60,0.1)" }}>
              <WifiOff size={12} /> Backend unreachable — start the FastAPI server
            </span>
          )}
          <nav className="flex gap-1 bg-[#161B22] rounded-lg p-1">
            {[
              { id: "editor", label: "Editor", icon: FileCode2 },
              { id: "report", label: "Report", icon: ShieldAlert },
              { id: "dashboard", label: "Dashboard", icon: Gauge },
              { id: "history", label: "History", icon: HistoryIcon },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className="px-3 py-1.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors"
                style={{ background: tab === t.id ? "#242A33" : "transparent", color: tab === t.id ? "#fff" : "#7A8497" }}
              >
                <t.icon size={13} /> {t.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-6">
        {/* ================= EDITOR TAB ================= */}
        {tab === "editor" && (
          <div className="grid grid-cols-1 lg:grid-cols-[1fr_260px] gap-5">
            <div className="rounded-xl border border-[#1E242C] overflow-hidden" style={{ background: "#0B0D11" }}>
              <div className="flex items-center justify-between px-4 py-2.5 border-b border-[#1E242C]" style={{ background: "#12161C" }}>
                <div className="flex items-center gap-2">
                  <div className="flex gap-1.5">
                    <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#E14B4B" }} />
                    <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#D8B23C" }} />
                    <div className="w-2.5 h-2.5 rounded-full" style={{ background: "#5FB1A0" }} />
                  </div>
                  <span className="text-xs text-slate-500 ml-2" style={{ fontFamily: "'JetBrains Mono', monospace" }}>{filename}</span>
                </div>
                <div className="flex items-center gap-2">
                  {Object.keys(LANG_META).map((l) => (
                    <button
                      key={l}
                      onClick={() => loadExample(l)}
                      className="text-[11px] px-2 py-1 rounded"
                      style={{ color: language === l ? "#5FB1A0" : "#5B6472", background: language === l ? "rgba(95,177,160,0.1)" : "transparent", fontFamily: "'JetBrains Mono', monospace" }}
                    >
                      {LANG_META[l].label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="relative flex" style={{ height: "480px" }}>
                <div className="select-none text-right pr-3 pl-3 pt-4 overflow-hidden" style={{ background: "#0E1116", color: "#3E4650", fontFamily: "'JetBrains Mono', monospace", fontSize: "12.5px", lineHeight: "21px", minWidth: "48px" }}>
                  {codeLines.map((_, idx) => {
                    const iss = issueLineMap[idx + 1];
                    return (
                      <div key={idx} className="relative" style={{ height: "21px" }}>
                        {iss && <span className="absolute -left-1 top-1.5 w-1.5 h-1.5 rounded-full" style={{ background: SEV[iss.severity].color }} />}
                        {idx + 1}
                      </div>
                    );
                  })}
                </div>
                <textarea
                  ref={codeRef}
                  value={code}
                  onChange={(e) => { setCode(e.target.value); setResult(null); }}
                  spellCheck={false}
                  className="flex-1 pt-4 pl-3 pr-4 bg-transparent text-slate-200 resize-none"
                  style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: "12.5px", lineHeight: "21px" }}
                />
                {scanning && <div className="scan-beam" />}
              </div>
              {error && <div className="px-4 py-2 text-[12px]" style={{ color: "#E14B4B", background: "rgba(225,75,75,0.08)" }}>{error}</div>}
              <div className="flex items-center justify-between px-4 py-3 border-t border-[#1E242C]" style={{ background: "#12161C" }}>
                <div className="flex items-center gap-3">
                  <span className="text-[11px] text-slate-500" style={{ fontFamily: "'JetBrains Mono', monospace" }}>{codeLines.length} lines</span>
                  <button onClick={() => fileInputRef.current.click()} className="flex items-center gap-1.5 text-[11px] text-slate-400 hover:text-slate-200">
                    <Upload size={12} /> Upload file
                  </button>
                  <button onClick={() => batchInputRef.current.click()} className="flex items-center gap-1.5 text-[11px] text-slate-400 hover:text-slate-200">
                    <FolderUp size={12} /> Upload project
                  </button>
                  <input ref={fileInputRef} type="file" className="hidden" onChange={onUploadFile} accept=".py,.js,.jsx,.java,.c,.h,.cpp,.cc,.hpp" />
                  <input ref={batchInputRef} type="file" multiple className="hidden" onChange={onUploadProject} accept=".py,.js,.jsx,.java,.c,.h,.cpp,.cc,.hpp" />
                </div>
                <button
                  onClick={runAnalysis}
                  disabled={scanning || !code.trim()}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium"
                  style={{ background: "#5FB1A0", color: "#0B0D11", opacity: scanning ? 0.6 : 1 }}
                >
                  {scanning ? <><span className="cursor-blink">▍</span> Scanning…</> : <><Play size={14} /> Analyze Code</>}
                </button>
              </div>
            </div>

            <aside className="rounded-xl border border-[#1E242C] p-4" style={{ background: "#0B0D11" }}>
              <h3 className="text-white text-sm font-medium mb-1 flex items-center gap-1.5"><Sparkles size={14} color="#5FB1A0" /> How this works</h3>
              <p className="text-[12px] text-slate-500 leading-relaxed mb-4">
                The FastAPI backend runs three real layers: pattern rules, a Python-AST pass (true parsing, real scoping, real syntax errors) for Python, and an indentation/brace structural pass for other languages. Confidence values reflect rule precision, not a trained classifier.
              </p>
              <div className="space-y-2">
                {["Pattern & security rules", "Python AST pass (real parser)", "Complexity & duplication", "Heuristic severity scoring"].map((s, i) => (
                  <div key={s} className="flex items-center gap-2 text-[12px] text-slate-400">
                    <span className="w-4 h-4 rounded-full flex items-center justify-center text-[10px]" style={{ background: "#1B222B", color: "#5FB1A0", fontFamily: "'JetBrains Mono', monospace" }}>{i + 1}</span>
                    {s}
                  </div>
                ))}
              </div>

              {batchResults && (
                <div className="mt-4 pt-4 border-t border-[#1E242C]">
                  <p className="text-[11px] text-slate-500 mb-2 tracking-wide">LAST PROJECT UPLOAD</p>
                  <p className="text-xs text-slate-400 mb-2">{batchResults.summary.file_count} files · avg score {batchResults.summary.average_score}</p>
                  <div className="space-y-1">
                    {batchResults.files.map((f) => (
                      <button key={f.id} onClick={() => { setResult(f); setLanguage(f.language); setTab("report"); }}
                        className="w-full flex justify-between text-[11px] px-2 py-1.5 rounded hover:bg-[#161B22] text-left">
                        <span className="text-slate-300 truncate">{f.filename}</span>
                        <span style={{ color: f.score >= 70 ? "#5FB1A0" : "#E88A3C", fontFamily: "'JetBrains Mono', monospace" }}>{f.score}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </aside>
          </div>
        )}

        {/* ================= REPORT TAB ================= */}
        {tab === "report" && (
          result ? (
            <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-5">
              <div className="space-y-4">
                <div className="rounded-xl border border-[#1E242C] p-5 flex flex-col items-center" style={{ background: "#0B0D11" }}>
                  <span className="text-[11px] text-slate-500 mb-2 tracking-wide" style={{ fontFamily: "'JetBrains Mono', monospace" }}>QUALITY SCORE</span>
                  <ScoreRing score={result.score} />
                  <span className="text-xs text-slate-500 mt-3">{LANG_META[result.language]?.label} · {result.metrics.loc} LOC · {result.filename}</span>
                </div>
                <div className="rounded-xl border border-[#1E242C] p-5" style={{ background: "#0B0D11" }}>
                  <span className="text-[11px] text-slate-500 mb-3 block tracking-wide" style={{ fontFamily: "'JetBrains Mono', monospace" }}>BREAKDOWN</span>
                  <SubScoreBar label="Bugs" value={result.sub_scores.bugs} />
                  <SubScoreBar label="Security" value={result.sub_scores.security} />
                  <SubScoreBar label="Maintainability" value={result.sub_scores.maintainability} />
                  <SubScoreBar label="Readability" value={result.sub_scores.readability} />
                  <SubScoreBar label="Performance" value={result.sub_scores.performance} />
                </div>
                {result.id && (
                  <div className="rounded-xl border border-[#1E242C] p-5" style={{ background: "#0B0D11" }}>
                    <span className="text-[11px] text-slate-500 mb-3 block tracking-wide" style={{ fontFamily: "'JetBrains Mono', monospace" }}>EXPORT</span>
                    <div className="flex gap-2">
                      <a href={api.exportJsonUrl(result.id)} className="flex-1 flex items-center justify-center gap-1.5 text-[12px] py-2 rounded-lg border border-[#242A33] text-slate-300 hover:bg-[#161B22]">
                        <Download size={12} /> JSON
                      </a>
                      <a href={api.exportCsvUrl(result.id)} className="flex-1 flex items-center justify-center gap-1.5 text-[12px] py-2 rounded-lg border border-[#242A33] text-slate-300 hover:bg-[#161B22]">
                        <Download size={12} /> CSV
                      </a>
                    </div>
                  </div>
                )}
              </div>

              <div className="space-y-4">
                <div className="flex items-center gap-2 flex-wrap">
                  {["all", "critical", "high", "medium", "low", "info"].map((s) => (
                    <button
                      key={s}
                      onClick={() => setSeverityFilter(s)}
                      className="px-3 py-1.5 rounded-full text-[11px] font-medium border flex items-center gap-1.5"
                      style={{
                        borderColor: severityFilter === s ? (s === "all" ? "#5FB1A0" : SEV[s].color) : "#1E242C",
                        color: severityFilter === s ? (s === "all" ? "#5FB1A0" : SEV[s].color) : "#7A8497",
                        background: severityFilter === s ? "rgba(95,177,160,0.06)" : "transparent",
                      }}
                    >
                      {s === "all" ? "All" : SEV[s].label} <span style={{ fontFamily: "'JetBrains Mono', monospace" }}>{s === "all" ? result.issues.length : result.counts[s]}</span>
                    </button>
                  ))}
                </div>

                {filteredIssues.length === 0 && (
                  <div className="rounded-xl border border-[#1E242C] p-8 text-center" style={{ background: "#0B0D11" }}>
                    <CircleCheck className="mx-auto mb-2" color="#5FB1A0" size={28} />
                    <p className="text-slate-400 text-sm">No issues in this category.</p>
                  </div>
                )}

                {filteredIssues.map((iss) => {
                  const Cat = CAT[iss.category];
                  const isOpen = expandedIssue === iss.id;
                  return (
                    <div key={iss.id} className="rounded-xl border overflow-hidden" style={{ background: "#0B0D11", borderColor: isOpen ? SEV[iss.severity].color + "55" : "#1E242C" }}>
                      <button onClick={() => setExpandedIssue(isOpen ? null : iss.id)} className="w-full flex items-start gap-3 p-4 text-left">
                        <div className="mt-0.5"><SevIcon sev={iss.severity} /></div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap mb-1">
                            <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded" style={{ color: SEV[iss.severity].color, background: SEV[iss.severity].bg }}>{SEV[iss.severity].label.toUpperCase()}</span>
                            <span className="text-[10px] text-slate-500 flex items-center gap-1"><Cat.icon size={10} /> {Cat.label}</span>
                            <span className="text-[10px] text-slate-600" style={{ fontFamily: "'JetBrains Mono', monospace" }}>Line {iss.line}</span>
                            <span className="text-[10px] text-slate-600" style={{ fontFamily: "'JetBrains Mono', monospace" }}>{iss.confidence}% confidence</span>
                            <span className="text-[10px] text-slate-600" style={{ fontFamily: "'JetBrains Mono', monospace" }}>via {iss.source}</span>
                          </div>
                          <p className="text-sm text-slate-200 font-medium">{iss.title}</p>
                        </div>
                        {isOpen ? <ChevronDown size={16} color="#5B6472" /> : <ChevronRight size={16} color="#5B6472" />}
                      </button>
                      {isOpen && (
                        <div className="px-4 pb-4 pt-1 border-t border-[#1E242C] space-y-3">
                          <div className="rounded-lg p-3" style={{ background: "#0E1116", fontFamily: "'JetBrains Mono', monospace", fontSize: "12px" }}>
                            <span className="text-slate-600 select-none mr-3">{iss.line}</span>
                            <span style={{ color: SEV[iss.severity].color }}>{(iss.code_line || iss.description || "").trim()}</span>
                          </div>
                          <div>
                            <p className="text-[11px] text-slate-500 mb-0.5 tracking-wide">REASON</p>
                            <p className="text-sm text-slate-300">{iss.reason}</p>
                          </div>
                          {iss.risk && (
                            <div>
                              <p className="text-[11px] text-slate-500 mb-0.5 tracking-wide">RISK</p>
                              <p className="text-sm text-slate-300">{iss.risk}</p>
                            </div>
                          )}
                          <div className="rounded-lg p-3" style={{ background: "rgba(95,177,160,0.06)", border: "1px solid rgba(95,177,160,0.2)" }}>
                            <p className="text-[11px] mb-0.5 tracking-wide" style={{ color: "#5FB1A0" }}>SUGGESTED FIX</p>
                            <p className="text-sm text-slate-200">{iss.fix}</p>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-[#1E242C] p-12 text-center" style={{ background: "#0B0D11" }}>
              <FileCode2 className="mx-auto mb-3" color="#3E4650" size={32} />
              <p className="text-slate-400 text-sm mb-1">No analysis yet</p>
              <p className="text-slate-600 text-xs mb-4">Run an analysis from the Editor tab to see the report here.</p>
              <button onClick={() => setTab("editor")} className="px-4 py-2 rounded-lg text-sm" style={{ background: "#5FB1A0", color: "#0B0D11" }}>Go to Editor</button>
            </div>
          )
        )}

        {/* ================= DASHBOARD TAB ================= */}
        {tab === "dashboard" && <Dashboard history={history} />}

        {/* ================= HISTORY TAB ================= */}
        {tab === "history" && (
          <HistoryPanel
            history={history}
            onLoad={loadHistoryEntry}
            onClear={async () => { await api.clearHistory(); refreshHistory(); setResult(null); }}
          />
        )}
      </main>
    </div>
  );
}

/* ---------------------------------------------------------------------- */
function Dashboard({ history }) {
  if (!history || history.length === 0) {
    return (
      <div className="rounded-xl border border-[#1E242C] p-12 text-center" style={{ background: "#0B0D11" }}>
        <Gauge className="mx-auto mb-3" color="#3E4650" size={32} />
        <p className="text-slate-400 text-sm">No analyses yet. Run a scan to populate the dashboard.</p>
      </div>
    );
  }
  const totalFiles = history.length;
  const avgScore = Math.round(history.reduce((s, h) => s + h.score, 0) / totalFiles);
  const totalIssues = history.reduce((s, h) => s + Object.values(h.counts).reduce((a, b) => a + b, 0), 0);
  const totalCritical = history.reduce((s, h) => s + (h.counts.critical || 0), 0);
  const totalSecurity = history.reduce((s, h) => s + (h.counts.critical || 0) + (h.counts.high || 0), 0);

  const sevTotals = ["critical", "high", "medium", "low", "info"].map((s) => ({
    name: SEV[s].label,
    value: history.reduce((sum, h) => sum + (h.counts[s] || 0), 0),
    color: SEV[s].color,
  }));

  const trend = history.map((h, i) => ({ name: `#${i + 1}`, score: h.score }));

  const stat = (label, value, color) => (
    <div className="rounded-xl border border-[#1E242C] p-4" style={{ background: "#0B0D11" }}>
      <p className="text-[11px] text-slate-500 mb-1 tracking-wide" style={{ fontFamily: "'JetBrains Mono', monospace" }}>{label.toUpperCase()}</p>
      <p className="text-2xl font-semibold" style={{ color: color || "#fff", fontFamily: "'JetBrains Mono', monospace" }}>{value}</p>
    </div>
  );

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {stat("Files Analyzed", totalFiles)}
        {stat("Avg Quality Score", avgScore, avgScore >= 70 ? "#5FB1A0" : "#E88A3C")}
        {stat("Total Issues", totalIssues)}
        {stat("Critical Issues", totalCritical, totalCritical > 0 ? "#E14B4B" : "#5FB1A0")}
        {stat("High+Critical Security", totalSecurity, totalSecurity > 0 ? "#E88A3C" : "#5FB1A0")}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-[#1E242C] p-5" style={{ background: "#0B0D11" }}>
          <p className="text-sm text-white font-medium mb-4">Quality Score Trend</p>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E242C" />
              <XAxis dataKey="name" tick={{ fill: "#5B6472", fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fill: "#5B6472", fontSize: 11 }} />
              <Tooltip contentStyle={{ background: "#161B22", border: "1px solid #242A33", borderRadius: 8, fontSize: 12 }} />
              <Line type="monotone" dataKey="score" stroke="#5FB1A0" strokeWidth={2} dot={{ r: 3, fill: "#5FB1A0" }} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="rounded-xl border border-[#1E242C] p-5" style={{ background: "#0B0D11" }}>
          <p className="text-sm text-white font-medium mb-4">Issues by Severity</p>
          <ResponsiveContainer width="100%" height={220}>
            <PieChart>
              <Pie data={sevTotals} dataKey="value" nameKey="name" innerRadius={45} outerRadius={75} paddingAngle={2}>
                {sevTotals.map((s, i) => <Cell key={i} fill={s.color} />)}
              </Pie>
              <Legend wrapperStyle={{ fontSize: 11, color: "#7A8497" }} />
              <Tooltip contentStyle={{ background: "#161B22", border: "1px solid #242A33", borderRadius: 8, fontSize: 12 }} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-[#1E242C] p-5" style={{ background: "#0B0D11" }}>
        <p className="text-sm text-white font-medium mb-4">Issues per Analysis</p>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={history.map((h, i) => ({ name: `#${i + 1}`, ...h.counts }))}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1E242C" />
            <XAxis dataKey="name" tick={{ fill: "#5B6472", fontSize: 11 }} />
            <YAxis tick={{ fill: "#5B6472", fontSize: 11 }} />
            <Tooltip contentStyle={{ background: "#161B22", border: "1px solid #242A33", borderRadius: 8, fontSize: 12 }} />
            <Bar dataKey="critical" stackId="a" fill={SEV.critical.color} />
            <Bar dataKey="high" stackId="a" fill={SEV.high.color} />
            <Bar dataKey="medium" stackId="a" fill={SEV.medium.color} />
            <Bar dataKey="low" stackId="a" fill={SEV.low.color} />
            <Bar dataKey="info" stackId="a" fill={SEV.info.color} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------------- */
function HistoryPanel({ history, onLoad, onClear }) {
  if (!history || history.length === 0) {
    return (
      <div className="rounded-xl border border-[#1E242C] p-12 text-center" style={{ background: "#0B0D11" }}>
        <HistoryIcon className="mx-auto mb-3" color="#3E4650" size={32} />
        <p className="text-slate-400 text-sm">No analysis history yet.</p>
      </div>
    );
  }
  return (
    <div className="rounded-xl border border-[#1E242C] overflow-hidden" style={{ background: "#0B0D11" }}>
      <div className="flex items-center justify-between px-5 py-3 border-b border-[#1E242C]">
        <p className="text-sm text-white font-medium">Analysis History ({history.length})</p>
        <button onClick={onClear} className="text-[11px] text-slate-500 hover:text-slate-300 flex items-center gap-1"><X size={12} /> Clear</button>
      </div>
      <div className="divide-y divide-[#1E242C]">
        {[...history].reverse().map((h, i) => {
          const total = Object.values(h.counts).reduce((a, b) => a + b, 0);
          const color = h.score >= 80 ? "#5FB1A0" : h.score >= 60 ? "#D8B23C" : h.score >= 40 ? "#E88A3C" : "#E14B4B";
          return (
            <button key={h.id} onClick={() => onLoad(h.id)} className="w-full flex items-center justify-between px-5 py-3 hover:bg-[#12161C] text-left">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 rounded-full flex items-center justify-center border-2" style={{ borderColor: color }}>
                  <span className="text-xs font-semibold" style={{ color, fontFamily: "'JetBrains Mono', monospace" }}>{Math.round(h.score)}</span>
                </div>
                <div>
                  <p className="text-sm text-slate-200">{h.filename} · {LANG_META[h.language]?.label}</p>
                  <p className="text-[11px] text-slate-500" style={{ fontFamily: "'JetBrains Mono', monospace" }}>{new Date(h.timestamp).toLocaleString()} · {h.loc} LOC · {total} issues</p>
                </div>
              </div>
              <ChevronRight size={16} color="#5B6472" />
            </button>
          );
        })}
      </div>
    </div>
  );
}
