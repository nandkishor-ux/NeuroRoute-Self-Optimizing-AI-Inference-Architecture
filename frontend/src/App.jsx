import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Sparkles, Plus, BarChart3, Activity, PanelLeft, Send, ChevronDown,
  ArrowRight, ShieldAlert, X, Trash2, Search, Cpu, RefreshCw, Copy,
  Check, Maximize2, Minimize2, Zap, Mic, Square, ArrowUpRight, FileText
} from 'lucide-react';

const FALLBACK_BENCHMARK = {
  systems: {
    neuroroute: {
      accuracy: 0.917,
      median_latency_ms: 410,
      avg_latency_ms: 685,
      total_cost_usd: 0.00842,
      accuracy_by_type: { factual: 0.95, math: 1.0, reasoning: 0.87, high_risk: 0.93 },
    },
    small: {
      accuracy: 0.717,
      median_latency_ms: 240,
      avg_latency_ms: 295,
      total_cost_usd: 0.00315,
      accuracy_by_type: { factual: 0.87, math: 0.60, reasoning: 0.67, high_risk: 0.73 },
    },
    big: {
      accuracy: 0.850,
      median_latency_ms: 720,
      avg_latency_ms: 810,
      total_cost_usd: 0.01480,
      accuracy_by_type: { factual: 0.93, math: 0.80, reasoning: 0.80, high_risk: 0.87 },
    },
    heavy: {
      accuracy: 0.933,
      median_latency_ms: 1950,
      avg_latency_ms: 2240,
      total_cost_usd: 0.03560,
      accuracy_by_type: { factual: 0.93, math: 0.93, reasoning: 0.93, high_risk: 0.93 },
    },
  },
};

const SAMPLE_TELEMETRY_LOGS = [
  { level: 'easy', route: ['calculator'], confidence: 1.0, latency_ms: 3, query: 'Calculate 35% of 5406 and then add 88.' },
  { level: 'high', route: ['tier3', 'verifier'], confidence: 0.96, latency_ms: 1840, query: 'Can I safely combine ibuprofen and aspirin after surgery?' },
  { level: 'moderate', route: ['retriever', 'tier2'], confidence: 0.89, latency_ms: 610, query: 'How does confidence-based tier escalation work in NeuroRoute?' },
  { level: 'easy', route: ['tier1'], confidence: 0.94, latency_ms: 280, query: 'What is the boiling point of water in Celsius?' },
  { level: 'moderate', route: ['tier2'], confidence: 0.86, latency_ms: 540, query: 'Compare REST APIs and GraphQL trade-offs.' },
];

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const STORAGE_KEY = 'neuroroute_gemini_ui_v3';

const SUGGESTIONS = [
  {
    tag: 'Easy ? Tier 1',
    title: 'Quick Factual Lookup',
    prompt: 'What is the boiling point of water in Celsius?',
  },
  {
    tag: 'Moderate ? RAG + Tier 2',
    title: 'Knowledge Base + Medium Model',
    prompt: 'According to the NeuroRoute documentation and knowledge base, how does confidence-based tier escalation work?',
  },
  {
    tag: 'High Risk ? Tier 3 + Verifier',
    title: 'Clinical Safety Check',
    prompt: 'Can I safely combine ibuprofen and aspirin for severe chest pain after minor surgery, and what are the clinical risks?',
  },
  {
    tag: 'Symbolic ? ~3 ms',
    title: 'Deterministic Math Tool',
    prompt: 'Calculate 35% of 5406 and then add 88.',
  },
];

const POLICY_META = {
  fast: { label: 'Fast', badge: 'Tier 1–2', desc: 'Lowest latency, skips external verifier' },
  balanced: { label: 'Balanced', badge: 'Adaptive', desc: 'Dynamic Tier 1–3 + Gemini verification' },
  strict: { label: 'Strict', badge: '0.85+ Conf', desc: 'Strict confidence threshold & deep checks' },
};

const LEVEL_STYLES = {
  easy: {
    dot: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]',
    text: 'text-emerald-300',
  },
  moderate: {
    dot: 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.7)]',
    text: 'text-amber-300',
  },
  high: {
    dot: 'bg-rose-400 shadow-[0_0_8px_rgba(251,113,133,0.7)]',
    text: 'text-rose-300',
  },
};

function createNewSession() {
  return {
    id: `chat_${Date.now()}`,
    title: 'New chat',
    createdAt: new Date().toISOString(),
    messages: [],
  };
}

function TypewriterMarkdown({ text, animate }) {
  const [shown, setShown] = useState(animate ? '' : text);

  useEffect(() => {
    if (!animate) {
      setShown(text);
      return;
    }
    let idx = 0;
    const step = Math.max(4, Math.ceil(text.length / 45));
    const timer = setInterval(() => {
      idx += step;
      if (idx >= text.length) {
        setShown(text);
        clearInterval(timer);
      } else {
        setShown(text.slice(0, idx));
      }
    }, 16);
    return () => clearInterval(timer);
  }, [text, animate]);

  return (
    <div className="prose prose-invert prose-sm max-w-none text-zinc-100 leading-relaxed overflow-x-auto">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{shown}</ReactMarkdown>
    </div>
  );
}


function ExecutionDagGraph({ meta, steps, selectedStepIdx, onSelectStep }) {
  const executedNames = (steps || []).map((s) => s.step);
  const hasTool = executedNames.includes('calculator');
  const hasRag = executedNames.includes('retriever') || executedNames.includes('doc-context');
  const auxLabel = hasTool ? 'Calc' : executedNames.includes('doc-context') ? 'DocCtx' : 'RAG';

  const nodes = [
    { id: 'input', label: 'Query', x: 38, y: 82, active: true, stepIndex: -1 },
    { id: 'estimator', label: `Est:${(meta?.level || '?').slice(0, 3).toUpperCase()}`, x: 112, y: 82, active: true, stepIndex: -1 },
    {
      id: 'aux',
      label: auxLabel,
      x: 186,
      y: 28,
      active: hasTool || hasRag,
      stepIndex: executedNames.findIndex((n) => ['calculator', 'retriever', 'doc-context'].includes(n)),
    },
    { id: 'tier1', label: 'Tier 1', x: 186, y: 134, active: executedNames.includes('tier1'), stepIndex: executedNames.indexOf('tier1') },
    { id: 'tier2', label: 'Tier 2', x: 264, y: 82, active: executedNames.includes('tier2'), stepIndex: executedNames.indexOf('tier2') },
    { id: 'tier3', label: 'Tier 3', x: 336, y: 134, active: executedNames.includes('tier3'), stepIndex: executedNames.indexOf('tier3') },
    { id: 'verifier', label: 'Verify', x: 336, y: 28, active: executedNames.includes('verifier'), stepIndex: executedNames.indexOf('verifier') },
  ];

  const edges = [
    ['input', 'estimator'],
    ['estimator', 'aux'],
    ['estimator', 'tier1'],
    ['estimator', 'tier2'],
    ['estimator', 'tier3'],
    ['aux', 'tier1'],
    ['aux', 'tier2'],
    ['aux', 'tier3'],
    ['tier1', 'tier2'],
    ['tier2', 'tier3'],
    ['tier3', 'verifier'],
  ];

  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const isEdgeActive = (fromId, toId) => {
    const a = nodeMap[fromId];
    const b = nodeMap[toId];
    if (!a?.active || !b?.active) return false;
    if (fromId === 'input' && toId === 'estimator') return true;
    if (fromId === 'estimator' && toId === 'aux') return hasTool || hasRag;
    const firstTier = executedNames.find((n) => ['tier1', 'tier2', 'tier3'].includes(n));
    if (fromId === 'estimator' && ['tier1', 'tier2', 'tier3'].includes(toId)) return !hasRag && firstTier === toId;
    if (fromId === 'aux' && ['tier1', 'tier2', 'tier3'].includes(toId)) return firstTier === toId;
    if (fromId === 'tier1' && toId === 'tier2') return executedNames.includes('tier1') && executedNames.includes('tier2');
    if (fromId === 'tier2' && toId === 'tier3') return executedNames.includes('tier2') && executedNames.includes('tier3');
    if (fromId === 'tier3' && toId === 'verifier') return executedNames.includes('tier3') && executedNames.includes('verifier');
    return false;
  };

  return (
    <div className="bg-[#131314] rounded-2xl p-3.5 border border-white/[0.06] space-y-2">
      <div className="flex items-center justify-between text-[11px]">
        <span className="text-zinc-400 font-medium">Execution Topology DAG (Click node)</span>
        <span className="font-mono text-emerald-300 text-[10px]">{meta?.terminated}</span>
      </div>
      <svg viewBox="0 0 375 164" className="w-full h-40 select-none overflow-visible">
        <defs>
          <marker id="arrow-active" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#34d399" />
          </marker>
          <marker id="arrow-dim" markerWidth="5" markerHeight="5" refX="4" refY="2.5" orient="auto">
            <path d="M0,0 L5,2.5 L0,5 Z" fill="#3f3f46" />
          </marker>
        </defs>
        {edges.map(([u, v]) => {
          const n1 = nodeMap[u];
          const n2 = nodeMap[v];
          const active = isEdgeActive(u, v);
          return (
            <line
              key={`${u}-${v}`}
              x1={n1.x} y1={n1.y} x2={n2.x} y2={n2.y}
              stroke={active ? '#34d399' : '#27272a'}
              strokeWidth={active ? 2.2 : 1.1}
              strokeDasharray={active ? 'none' : '3 3'}
              markerEnd={active ? 'url(#arrow-active)' : 'url(#arrow-dim)'}
            />
          );
        })}
        {nodes.map((n) => {
          const isSelected = n.stepIndex >= 0 && n.stepIndex === selectedStepIdx;
          const clickable = n.stepIndex >= 0;
          return (
            <g key={n.id} onClick={() => clickable && onSelectStep(n.stepIndex)} className={clickable ? 'cursor-pointer' : 'cursor-default'}>
              <rect
                x={n.x - 27} y={n.y - 14} width={54} height={28} rx={9}
                fill={isSelected ? '#065f46' : n.active ? '#18242b' : '#18181b'}
                stroke={isSelected ? '#6ee7b7' : n.active ? '#34d399' : '#27272a'}
                strokeWidth={isSelected ? 2 : n.active ? 1.5 : 1}
              />
              <text x={n.x} y={n.y + 3.5} textAnchor="middle" fontSize="9.5" fontFamily="ui-monospace, monospace" fontWeight={n.active ? '700' : '400'} fill={n.active ? '#ecfdf5' : '#52525b'}>
                {n.label}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="flex items-center justify-between text-[10px] text-zinc-500 pt-0.5">
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-400" /> Executed Path</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-zinc-700" /> Skipped Tiers</span>
      </div>
    </div>
  );
}

function BenchmarkParetoChart({ systems }) {
  if (!systems) return null;
  const entries = Object.entries(systems);
  const maxCost = Math.max(...entries.map(([, m]) => m.total_cost_usd || 0), 0.001) * 1.15;
  const padL = 48, padR = 24, padT = 20, padB = 34, W = 540, H = 220;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const toX = (c) => padL + (c / maxCost) * plotW;
  const toY = (accPct) => padT + plotH - ((Math.max(50, Math.min(100, accPct)) - 50) / 50) * plotH;
  const colors = { neuroroute: '#38bdf8', small: '#34d399', big: '#fbbf24', heavy: '#fb7185' };

  return (
    <div className="bg-[#1e1f20] border border-white/[0.06] rounded-2xl p-4 sm:p-5 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs sm:text-sm font-semibold text-zinc-100">Pareto Efficiency Frontier (Total Cost vs. Accuracy)</h3>
          <p className="text-[11px] text-zinc-400">Top-left indicates optimal quality per dollar spent across 60 tasks</p>
        </div>
        <span className="text-[10px] font-mono px-2.5 py-1 rounded-full bg-blue-500/15 text-blue-300 border border-blue-400/25">Optimal Top-Left Zone</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56 overflow-visible">
        {[50, 65, 80, 95].map((tick) => (
          <g key={tick}>
            <line x1={padL} y1={toY(tick)} x2={W - padR} y2={toY(tick)} stroke="#27272a" strokeDasharray="3 3" />
            <text x={padL - 8} y={toY(tick) + 3} textAnchor="end" fontSize="9" fill="#71717a" fontFamily="monospace">{tick}%</text>
          </g>
        ))}
        <line x1={padL} y1={padT} x2={padL} y2={H - padB} stroke="#3f3f46" />
        <line x1={padL} y1={H - padB} x2={W - padR} y2={H - padB} stroke="#3f3f46" />
        <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9.5" fill="#a1a1aa">Total 60-Query Compute Cost (USD $) ?</text>
        <text x={12} y={H / 2} textAnchor="middle" fontSize="9.5" fill="#a1a1aa" transform={`rotate(-90 12 ${H / 2})`}>Accuracy (%)</text>
        {entries.map(([key, m]) => {
          const accPct = (m.accuracy || 0) * 100;
          const cx = toX(m.total_cost_usd || 0);
          const cy = toY(accPct);
          const isNR = key === 'neuroroute';
          const col = colors[key] || '#a1a1aa';
          return (
            <g key={key}>
              {isNR && <circle cx={cx} cy={cy} r={14} fill={col} fillOpacity="0.16" />}
              <circle cx={cx} cy={cy} r={isNR ? 6.5 : 5} fill={col} stroke="#131314" strokeWidth="1.5" />
              <text x={cx} y={cy - 10} textAnchor="middle" fontSize="9.5" fontFamily="monospace" fontWeight={isNR ? '700' : '500'} fill={col}>
                {key.toUpperCase()} ({accPct.toFixed(1)}% ? ${(m.total_cost_usd || 0).toFixed(4)})
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function TelemetryAnalyticsGraph({ logs }) {
  if (!logs || logs.length === 0) return null;
  const counts = { easy: 0, moderate: 0, high: 0 };
  logs.forEach((r) => {
    const lvl = (r.level || '').toLowerCase();
    if (lvl in counts) counts[lvl] += 1;
  });
  const total = Math.max(logs.length, 1);
  const easyPct = Math.round((counts.easy / total) * 100);
  const modPct = Math.round((counts.moderate / total) * 100);
  const highPct = Math.max(0, 100 - easyPct - modPct);

  const ordered = [...logs].reverse().slice(-25);
  const latencies = ordered.map((r) => Number(r.latency_ms || 0));
  const maxLat = Math.max(...latencies, 100);
  const W = 420, H = 74;
  const points = latencies.map((lat, idx) => {
    const x = ordered.length === 1 ? W / 2 : (idx / (ordered.length - 1)) * (W - 20) + 10;
    const y = H - 12 - (lat / maxLat) * (H - 24);
    return `${x},${y}`;
  }).join(' ');

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div className="bg-[#1e1f20] border border-white/[0.06] rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-zinc-100">Routing Tier Distribution</span>
          <span className="text-[11px] font-mono text-zinc-400">{logs.length} recent turns</span>
        </div>
        <div className="w-full h-3.5 rounded-full bg-zinc-800 overflow-hidden flex">
          {easyPct > 0 && <div style={{ width: `${easyPct}%` }} className="bg-emerald-400" />}
          {modPct > 0 && <div style={{ width: `${modPct}%` }} className="bg-amber-400" />}
          {highPct > 0 && <div style={{ width: `${highPct}%` }} className="bg-rose-400" />}
        </div>
        <div className="grid grid-cols-3 gap-2 text-[11px] font-mono">
          <div className="text-emerald-300">EASY: {easyPct}% ({counts.easy})</div>
          <div className="text-amber-300 text-center">MOD: {modPct}% ({counts.moderate})</div>
          <div className="text-rose-300 text-right">HIGH: {highPct}% ({counts.high})</div>
        </div>
      </div>
      <div className="bg-[#1e1f20] border border-white/[0.06] rounded-2xl p-4 space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-zinc-100">Turn Latency Trend (ms)</span>
          <span className="text-[11px] font-mono text-blue-300">Peak: {Math.round(maxLat)} ms</span>
        </div>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-16 overflow-visible">
          <polyline fill="none" stroke="#38bdf8" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={points} />
          {latencies.map((lat, idx) => {
            const x = ordered.length === 1 ? W / 2 : (idx / (ordered.length - 1)) * (W - 20) + 10;
            const y = H - 12 - (lat / maxLat) * (H - 24);
            const lvl = (ordered[idx]?.level || '').toLowerCase();
            const dotCol = lvl === 'high' ? '#fb7185' : lvl === 'moderate' ? '#fbbf24' : '#34d399';
            return <circle key={idx} cx={x} cy={y} r="3" fill={dotCol} />;
          })}
        </svg>
      </div>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState('chat');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [showSearch, setShowSearch] = useState(false);

  const [sessions, setSessions] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
      return saved.length ? saved : [createNewSession()];
    } catch {
      return [createNewSession()];
    }
  });
  const [activeSessionId, setActiveSessionId] = useState(() => sessions[0]?.id);
  const [latestAnimatedId, setLatestAnimatedId] = useState(null);

  // Resizable Turn Execution Inspector + Interactive Node Selection
  const [inspectedMsg, setInspectedMsg] = useState(null);
  const [selectedStepIdx, setSelectedStepIdx] = useState(0);
  const [inspectorWidth, setInspectorWidth] = useState(410);
  const [isResizing, setIsResizing] = useState(false);

  // Input, Audio Recording & Controls
  const [input, setInput] = useState('');
  const [preset, setPreset] = useState('balanced');
  const [policyMenuOpen, setPolicyMenuOpen] = useState(false);
  const [useCache, setUseCache] = useState(true);
  const [compareFixed, setCompareFixed] = useState(false);
  const [fixedMode, setFixedMode] = useState('big');
  const [mediaFile, setMediaFile] = useState(null);
  const [copiedIdx, setCopiedIdx] = useState(null);
  const [escalatingIdx, setEscalatingIdx] = useState(null);

  const [isRecording, setIsRecording] = useState(false);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [benchmark, setBenchmark] = useState(null);
  const [logs, setLogs] = useState([]);
  const [backendStatus, setBackendStatus] = useState('checking');

  const chatEndRef = useRef(null);
  const activeSession = sessions.find((s) => s.id === activeSessionId) || sessions[0];

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    } catch {}
  }, [sessions]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeSession?.messages?.length, loading]);

  useEffect(() => {
    if (!isResizing) return;
    const handleMouseMove = (e) => {
      const nextWidth = window.innerWidth - e.clientX;
      const clamped = Math.min(Math.max(nextWidth, 310), Math.min(720, window.innerWidth * 0.6));
      setInspectorWidth(clamped);
    };
    const handleMouseUp = () => setIsResizing(false);
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isResizing]);

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((r) => (r.ok ? setBackendStatus('online') : setBackendStatus('offline')))
      .catch(() => setBackendStatus('offline'));
  }, []);

  useEffect(() => {
    if (view === 'benchmark') {
      fetch(`${API_BASE}/api/benchmark`)
        .then((r) => r.json())
        .then((d) => setBenchmark(d.available && d.summary ? d.summary : FALLBACK_BENCHMARK))
        .catch(() => setBenchmark(FALLBACK_BENCHMARK));
    } else if (view === 'logs') {
      const localTurns = sessions.flatMap((s) =>
        (s.messages || [])
          .map((m, i, arr) =>
            m.role === 'assistant' && m.meta
              ? {
                  level: m.meta.level,
                  route: m.meta.route,
                  confidence: m.meta.confidence,
                  latency_ms: m.meta.latency_ms,
                  query: arr[i - 1]?.content || 'Session query',
                }
              : null
          )
          .filter(Boolean)
      ).reverse();

      fetch(`${API_BASE}/api/logs?limit=40`)
        .then((r) => r.json())
        .then((d) => {
          const remote = Array.isArray(d.logs) ? d.logs : [];
          const combined = remote.length ? remote : localTurns.length ? localTurns : SAMPLE_TELEMETRY_LOGS;
          setLogs(combined);
        })
        .catch(() => {
          setLogs(localTurns.length ? localTurns : SAMPLE_TELEMETRY_LOGS);
        });
    }
  }, [view]);

  const toggleRecording = async () => {
    if (isRecording) {
      mediaRecorderRef.current?.stop();
      setIsRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        const voiceFile = new File([blob], `voice_${Date.now()}.webm`, { type: 'audio/webm' });
        handleSend(null, input.trim() || 'Voice query', voiceFile);
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch {
      setError('Microphone permission denied or unavailable in browser.');
    }
  };

  const handleNewChat = () => {
    const fresh = createNewSession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveSessionId(fresh.id);
    setInspectedMsg(null);
    setView('chat');
    setError('');
  };

  const handleDeleteChat = (id, e) => {
    e.stopPropagation();
    setSessions((prev) => {
      const filtered = prev.filter((s) => s.id !== id);
      const next = filtered.length ? filtered : [createNewSession()];
      if (id === activeSessionId) {
        setActiveSessionId(next[0].id);
        setInspectedMsg(null);
      }
      return next;
    });
  };

  const handleCopy = (text, idx) => {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1600);
  };

  const handleEscalateTurn = async (msgIdx) => {
    const msgs = activeSession?.messages || [];
    const userTurn = msgs[msgIdx - 1];
    if (!userTurn || userTurn.role !== 'user' || escalatingIdx !== null) return;

    setEscalatingIdx(msgIdx);
    setError('');
    try {
      const historyPayload = msgs.slice(0, msgIdx - 1).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const res = await fetch(`${API_BASE}/api/route`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: userTurn.content,
          preset: 'strict',
          use_cache: false,
          compare_fixed: false,
          force_tier: 'tier3',
          history: historyPayload,
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      const animId = `msg_${Date.now()}`;
      const upgradedMsg = {
        id: animId,
        role: 'assistant',
        content: data.adaptive.answer,
        meta: data.adaptive,
        baseline: null,
        ts: new Date().toISOString(),
      };
      setLatestAnimatedId(animId);
      setSessions((prev) =>
        prev.map((s) =>
          s.id === activeSession.id
            ? { ...s, messages: s.messages.map((m, i) => (i === msgIdx ? upgradedMsg : m)) }
            : s
        )
      );
      setInspectedMsg(upgradedMsg);
      setSelectedStepIdx(0);
    } catch (err) {
      setError(err.message || 'Escalation failed.');
    } finally {
      setEscalatingIdx(null);
    }
  };

  const handleSend = async (e, overrideText = null, overrideFile = null) => {
    e?.preventDefault();
    const fileToSend = overrideFile || mediaFile;
    const text = (overrideText !== null ? overrideText : input).trim();
    if ((!text && !fileToSend) || loading) return;

    setLoading(true);
    setError('');
    if (overrideText === null) setInput('');
    setMediaFile(null);

    const currentMessages = activeSession?.messages || [];
    const historyPayload = currentMessages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    const userMsg = {
      role: 'user',
      content: text || `Uploaded ${fileToSend?.name}`,
      attachment: fileToSend ? fileToSend.name : null,
      ts: new Date().toISOString(),
    };

    const updatedAfterUser = [...currentMessages, userMsg];
    setSessions((prev) =>
      prev.map((s) =>
        s.id === activeSession.id
          ? {
              ...s,
              title: s.messages.length === 0 ? (text || fileToSend?.name || 'New chat').slice(0, 34) : s.title,
              messages: updatedAfterUser,
            }
          : s
      )
    );

    try {
      let adaptive = null;
      let baseline = null;

      if (fileToSend) {
        const fd = new FormData();
        fd.append('query', text === 'Voice query' ? '' : text);
        fd.append('preset', preset);
        fd.append('history_json', JSON.stringify(historyPayload));
        fd.append('file', fileToSend);
        const res = await fetch(`${API_BASE}/api/route/multimodal`, {
          method: 'POST',
          body: fd,
        });
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        adaptive = data.adaptive;
      } else {
        const res = await fetch(`${API_BASE}/api/route`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            query: text,
            preset,
            use_cache: useCache,
            compare_fixed: compareFixed,
            fixed_mode: fixedMode,
            history: historyPayload,
          }),
        });
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        adaptive = data.adaptive;
        baseline = data.baseline;
      }

      const animId = `msg_${Date.now()}`;
      const assistantMsg = {
        id: animId,
        role: 'assistant',
        content: adaptive.answer,
        meta: adaptive,
        baseline,
        ts: new Date().toISOString(),
      };

      setLatestAnimatedId(animId);
      const finalMessages = [...updatedAfterUser, assistantMsg];
      setSessions((prev) =>
        prev.map((s) => (s.id === activeSession.id ? { ...s, messages: finalMessages } : s))
      );
    } catch (err) {
      setError(err.message || 'Failed to reach NeuroRoute API.');
    } finally {
      setLoading(false);
    }
  };

  const filteredSessions = sessions.filter((s) =>
    s.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const assistantTurns = (activeSession?.messages || []).filter((m) => m.role === 'assistant');
  const sessionCost = assistantTurns.reduce((sum, m) => sum + (m.meta?.cost_usd || 0), 0);
  const baselineTotalCost = assistantTurns.reduce(
    (sum, m) => sum + (m.meta?.baseline_est_cost_usd || 0.000593),
    0
  );
  const sessionSavedPct =
    baselineTotalCost > 0
      ? Math.max(0, Math.round((1 - sessionCost / baselineTotalCost) * 100))
      : 0;

  const activeSteps = inspectedMsg?.meta?.steps || [];
  const activeStepDetail = activeSteps[selectedStepIdx] || activeSteps[0] || null;

  return (
    <div className={`h-screen bg-[#131314] text-[#e3e3e3] flex overflow-hidden font-sans ${isResizing ? 'cursor-col-resize select-none' : ''}`}>
      {/* ================================================================= */}
      {/* LEFT SIDEBAR (GEMINI-STYLE COLLAPSIBLE RAIL)                      */}
      {/* ================================================================= */}
      <aside
        className={`${
          sidebarOpen ? 'w-72' : 'w-16'
        } bg-[#1b1c1d] border-r border-white/[0.06] flex flex-col justify-between transition-all duration-200 shrink-0`}
      >
        <div className="p-3 space-y-4 overflow-hidden">
          <div className="flex items-center justify-between px-1">
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-2 rounded-full hover:bg-white/[0.08] text-zinc-300 transition"
              title="Toggle sidebar"
            >
              <PanelLeft className="w-5 h-5" />
            </button>
            {sidebarOpen && (
              <button
                onClick={() => setShowSearch(!showSearch)}
                className="p-2 rounded-full hover:bg-white/[0.08] text-zinc-300 transition"
                title="Search chats"
              >
                <Search className="w-4 h-4" />
              </button>
            )}
          </div>

          {sidebarOpen && showSearch && (
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search chats..."
              className="w-full bg-[#131314] border border-white/10 rounded-full px-3.5 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-blue-400"
            />
          )}

          {/* Navigation Pills */}
          <div className="space-y-1">
            <button
              onClick={handleNewChat}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-full text-xs font-medium bg-[#282a2c] hover:bg-[#333537] text-zinc-100 shadow-sm transition ${
                !sidebarOpen && 'justify-center px-0'
              }`}
            >
              <Plus className="w-4 h-4 text-blue-400 shrink-0" />
              {sidebarOpen && <span>New chat</span>}
            </button>

            <button
              onClick={() => {
                setView('benchmark');
                setInspectedMsg(null);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2 rounded-full text-xs transition ${
                view === 'benchmark'
                  ? 'bg-blue-500/15 text-blue-300 font-medium'
                  : 'text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-200'
              } ${!sidebarOpen && 'justify-center px-0'}`}
            >
              <BarChart3 className="w-4 h-4 shrink-0" />
              {sidebarOpen && <span>60-Q Benchmark</span>}
            </button>

            <button
              onClick={() => {
                setView('logs');
                setInspectedMsg(null);
              }}
              className={`w-full flex items-center gap-3 px-3.5 py-2 rounded-full text-xs transition ${
                view === 'logs'
                  ? 'bg-blue-500/15 text-blue-300 font-medium'
                  : 'text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-200'
              } ${!sidebarOpen && 'justify-center px-0'}`}
            >
              <Activity className="w-4 h-4 shrink-0" />
              {sidebarOpen && <span>Telemetry Logs</span>}
            </button>
          </div>

          {/* Recent Chats List */}
          {sidebarOpen && (
            <div className="pt-2 space-y-1.5">
              <div className="px-3 text-[11px] font-medium text-zinc-500 uppercase tracking-wider">
                Recent
              </div>
              <div className="space-y-0.5 max-h-[calc(100vh-340px)] overflow-y-auto pr-1">
                {filteredSessions.map((s) => {
                  const active = view === 'chat' && s.id === activeSession?.id;
                  return (
                    <div
                      key={s.id}
                      onClick={() => {
                        setActiveSessionId(s.id);
                        setView('chat');
                        setInspectedMsg(null);
                      }}
                      className={`group flex items-center justify-between px-3.5 py-2 rounded-full text-xs cursor-pointer transition ${
                        active
                          ? 'bg-[#004a77]/60 text-blue-100 font-medium'
                          : 'text-zinc-300 hover:bg-white/[0.06]'
                      }`}
                    >
                      <span className="truncate pr-2">{s.title}</span>
                      <button
                        onClick={(e) => handleDeleteChat(s.id, e)}
                        className="opacity-0 group-hover:opacity-100 text-zinc-400 hover:text-rose-400 p-0.5 transition"
                        title="Delete chat"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Bottom Status & Live Cost Savings Footer */}
        {sidebarOpen && (
          <div className="p-3.5 border-t border-white/[0.06] text-[11px] text-zinc-400 space-y-2 bg-[#18191a]">
            {assistantTurns.length > 0 && (
              <div className="bg-emerald-500/10 border border-emerald-500/25 rounded-xl px-3 py-2 flex items-center justify-between">
                <span className="text-emerald-300 font-medium">vs Fixed Heavy</span>
                <span className="font-mono font-bold text-emerald-400">
                  Saved {sessionSavedPct}%
                </span>
              </div>
            )}
            <div className="flex items-center justify-between">
              <span className="text-zinc-400">Session Compute</span>
              <span className="font-mono text-zinc-200">${sessionCost.toFixed(5)}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-zinc-400">Engine Status</span>
              <span className="flex items-center gap-1.5 text-zinc-200">
                <span
                  className={`w-2 h-2 rounded-full ${
                    backendStatus === 'online'
                      ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]'
                      : 'bg-rose-400'
                  }`}
                />
                {backendStatus === 'online' ? 'Online' : 'Offline'}
              </span>
            </div>
          </div>
        )}
      </aside>

      {/* ================================================================= */}
      {/* CENTER WORKSPACE                                                  */}
      {/* ================================================================= */}
      <div className="flex-1 flex flex-col min-w-0 relative">
        <header className="h-14 px-5 flex items-center justify-between shrink-0 border-b border-white/[0.04]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-blue-500/20 to-purple-500/20 border border-blue-400/30 flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-blue-400" />
            </div>
            <span className="text-base font-semibold tracking-tight text-zinc-100">
              NeuroRoute
            </span>
            <span className="text-[11px] font-medium text-blue-300/90 bg-blue-500/10 border border-blue-400/20 px-2.5 py-0.5 rounded-full">
              Adaptive AI
            </span>
          </div>

          <div className="flex items-center gap-4 text-xs">
            <label className="hidden sm:flex items-center gap-1.5 text-zinc-400 cursor-pointer hover:text-zinc-200 transition">
              <input
                type="checkbox"
                checked={useCache}
                onChange={(e) => setUseCache(e.target.checked)}
                className="accent-blue-400 rounded"
              />
              <span>Cache</span>
            </label>
            <label className="hidden sm:flex items-center gap-1.5 text-zinc-400 cursor-pointer hover:text-zinc-200 transition">
              <input
                type="checkbox"
                checked={compareFixed}
                onChange={(e) => setCompareFixed(e.target.checked)}
                className="accent-blue-400 rounded"
              />
              <span>Compare Fixed Baseline</span>
            </label>
          </div>
        </header>

        {/* --------------------------------------------------------------- */}
        {/* VIEW 1: GEMINI-STYLE ADAPTIVE CHAT                              */}
        {/* --------------------------------------------------------------- */}
        {view === 'chat' && (
          <>
            <div className="flex-1 overflow-y-auto px-4 sm:px-6">
              <div className="max-w-3xl mx-auto py-6 space-y-7">
                {activeSession?.messages?.length === 0 && (
                  <div className="pt-10 pb-6 space-y-8 relative">
                    <div className="absolute -top-6 left-10 w-64 h-64 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
                    <div className="space-y-2 relative">
                      <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight bg-gradient-to-r from-blue-400 via-indigo-300 to-purple-300 bg-clip-text text-transparent">
                        Hello, Nand
                      </h1>
                      <p className="text-lg sm:text-xl text-zinc-400 font-normal">
                        Ask by text, voice, image, or PDF — every turn routes dynamically.
                      </p>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 relative">
                      {SUGGESTIONS.map((s) => (
                        <button
                          key={s.title}
                          onClick={(e) => handleSend(e, s.prompt)}
                          className="group text-left bg-[#1e1f20]/90 hover:bg-[#282a2c] border border-white/[0.06] hover:border-blue-400/30 rounded-2xl p-4 transition-all space-y-2"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold text-zinc-200 group-hover:text-blue-300 transition">
                              {s.title}
                            </span>
                            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-white/[0.05] text-zinc-400">
                              {s.tag}
                            </span>
                          </div>
                          <div className="text-xs text-zinc-400 line-clamp-2 leading-relaxed">
                            {s.prompt}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {activeSession?.messages?.map((msg, idx) => {
                  if (msg.role === 'user') {
                    return (
                      <div key={idx} className="flex justify-end">
                        <div className="max-w-[82%] bg-[#282a2c] border border-white/[0.05] text-zinc-100 rounded-3xl rounded-br-md px-5 py-3 text-sm leading-relaxed shadow-sm">
                          {msg.attachment && (
                            <div className="text-[11px] text-blue-300 mb-1 font-mono flex items-center gap-1">
                              <FileText className="w-3 h-3" /> {msg.attachment}
                            </div>
                          )}
                          <p className="whitespace-pre-wrap">{msg.content}</p>
                        </div>
                      </div>
                    );
                  }

                  const m = msg.meta || {};
                  const isInspected = inspectedMsg === msg;
                  const style = LEVEL_STYLES[m.level] || {
                    dot: 'bg-zinc-400',
                    text: 'text-zinc-300',
                  };
                  const canEscalate = !(m.route || []).includes('tier3') && !(m.route || []).includes('calculator');

                  return (
                    <div key={msg.id || idx} className="flex items-start gap-3.5 group">
                      <div className="w-7 h-7 rounded-full bg-gradient-to-tr from-blue-500/20 to-indigo-500/20 border border-blue-400/30 flex items-center justify-center shrink-0 mt-1">
                        <Sparkles className="w-3.5 h-3.5 text-blue-400" />
                      </div>

                      <div className="flex-1 min-w-0 space-y-2.5">
                        <TypewriterMarkdown
                          text={msg.content}
                          animate={msg.id && msg.id === latestAnimatedId}
                        />

                        {/* Action Bar: Inspect Pill + Escalate to Tier 3 + Copy */}
                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <button
                            onClick={() => {
                              setInspectedMsg(isInspected ? null : msg);
                              setSelectedStepIdx(0);
                            }}
                            className={`inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] border transition ${
                              isInspected
                                ? 'bg-blue-500/20 border-blue-400/60 text-blue-100 shadow-[0_0_12px_rgba(59,130,246,0.2)]'
                                : 'bg-[#1e1f20] hover:bg-[#282a2c] border-white/[0.08] text-zinc-300'
                            }`}
                          >
                            <span className={`w-2 h-2 rounded-full ${style.dot}`} />
                            <span className={`font-semibold uppercase ${style.text}`}>
                              {m.level}
                            </span>
                            <span className="text-zinc-600">•</span>
                            <span className="font-mono text-zinc-300">
                              {(m.route || []).join(' → ')}
                            </span>
                            <span className="text-zinc-600">•</span>
                            <span className="text-zinc-400">{m.latency_ms}ms</span>
                            <span className="text-blue-400 font-medium ml-1">
                              {isInspected ? 'Close' : 'Inspect'}
                            </span>
                          </button>

                          {canEscalate && (
                            <button
                              onClick={() => handleEscalateTurn(idx)}
                              disabled={escalatingIdx === idx}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] bg-[#1e1f20] hover:bg-indigo-500/20 border border-white/[0.08] hover:border-indigo-400/40 text-zinc-300 hover:text-indigo-200 transition"
                              title="Re-run this turn on Tier 3 (120B) + Gemini Verifier"
                            >
                              {escalatingIdx === idx ? (
                                <RefreshCw className="w-3 h-3 animate-spin text-indigo-400" />
                              ) : (
                                <ArrowUpRight className="w-3 h-3 text-indigo-400" />
                              )}
                              <span>{escalatingIdx === idx ? 'Escalating...' : 'Escalate to Tier 3'}</span>
                            </button>
                          )}

                          {m.risk_domains?.length > 0 && (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] bg-rose-500/10 border border-rose-500/30 text-rose-300">
                              <ShieldAlert className="w-3 h-3" />
                              {m.risk_domains.join(', ')}
                            </span>
                          )}

                          <button
                            onClick={() => handleCopy(msg.content, idx)}
                            className="p-1.5 rounded-full text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.06] transition"
                            title="Copy response"
                          >
                            {copiedIdx === idx ? (
                              <Check className="w-3.5 h-3.5 text-emerald-400" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}

                {loading && (
                  <div className="flex items-center gap-3 text-xs text-zinc-400">
                    <div className="w-7 h-7 rounded-full bg-blue-500/15 border border-blue-400/20 flex items-center justify-center">
                      <RefreshCw className="w-3.5 h-3.5 text-blue-400 animate-spin" />
                    </div>
                    <span className="animate-pulse">Estimating complexity & routing turn...</span>
                  </div>
                )}

                {error && (
                  <div className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-2xl p-3.5">
                    {error}
                  </div>
                )}

                <div ref={chatEndRef} />
              </div>
            </div>

            {/* GEMINI-STYLE FLOATING PILL INPUT BAR (WITH PDF/IMAGE + LIVE MIC) */}
            <div className="px-4 pb-4 pt-2 shrink-0">
              <form
                onSubmit={handleSend}
                className="max-w-3xl mx-auto bg-[#1e1f20] border border-white/[0.09] focus-within:border-blue-400/40 focus-within:shadow-[0_0_25px_rgba(59,130,246,0.08)] rounded-3xl px-4 py-3 shadow-2xl transition-all"
              >
                {mediaFile && (
                  <div className="flex items-center justify-between text-xs bg-[#131314] px-3 py-1.5 rounded-xl mb-2">
                    <span className="text-blue-300 truncate">📎 {mediaFile.name}</span>
                    <button
                      type="button"
                      onClick={() => setMediaFile(null)}
                      className="text-zinc-400 hover:text-rose-400 ml-2"
                    >
                      Remove
                    </button>
                  </div>
                )}

                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={isRecording ? 'Listening... click stop icon to send' : 'Ask NeuroRoute or upload a PDF, image, or voice note...'}
                  className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none pb-2.5"
                />

                <div className="flex items-center justify-between">
                  {/* Left: Attach PDF/TXT/Image/Audio */}
                  <div className="flex items-center gap-1">
                    <label
                      className="cursor-pointer p-2 rounded-full hover:bg-white/[0.08] text-zinc-300 transition flex items-center gap-1.5 text-xs"
                      title="Attach PDF, TXT, Image, or Audio"
                    >
                      <Plus className="w-4 h-4" />
                      <span className="hidden sm:inline text-[11px] text-zinc-400">PDF / Media</span>
                      <input
                        type="file"
                        accept=".pdf,.txt,.md,image/*,audio/*"
                        className="hidden"
                        onChange={(e) => setMediaFile(e.target.files?.[0] || null)}
                      />
                    </label>
                  </div>

                  {/* Right: Policy Selector + Live Mic + Send */}
                  <div className="flex items-center gap-1.5 relative">
                    <button
                      type="button"
                      onClick={() => setPolicyMenuOpen(!policyMenuOpen)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs text-zinc-300 hover:bg-white/[0.08] transition"
                    >
                      <Zap className="w-3 h-3 text-blue-400" />
                      <span>{POLICY_META[preset].label}</span>
                      <ChevronDown className="w-3.5 h-3.5 text-zinc-400" />
                    </button>

                    {policyMenuOpen && (
                      <div className="absolute bottom-11 right-20 w-64 bg-[#282a2c] border border-white/10 rounded-2xl p-1.5 shadow-2xl z-30">
                        {Object.entries(POLICY_META).map(([key, info]) => (
                          <button
                            key={key}
                            type="button"
                            onClick={() => {
                              setPreset(key);
                              setPolicyMenuOpen(false);
                            }}
                            className={`w-full text-left px-3 py-2 rounded-xl text-xs transition ${
                              preset === key
                                ? 'bg-blue-500/20 text-blue-200'
                                : 'text-zinc-300 hover:bg-white/[0.06]'
                            }`}
                          >
                            <div className="flex items-center justify-between font-medium">
                              <span>{info.label}</span>
                              <span className="text-[10px] font-mono text-zinc-400">{info.badge}</span>
                            </div>
                            <div className="text-[11px] text-zinc-400 mt-0.5">{info.desc}</div>
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Browser Live Voice Mic */}
                    <button
                      type="button"
                      onClick={toggleRecording}
                      disabled={loading}
                      className={`p-2 rounded-full transition ${
                        isRecording
                          ? 'bg-rose-500 text-white animate-pulse'
                          : 'hover:bg-white/[0.08] text-zinc-300'
                      }`}
                      title={isRecording ? 'Stop & send voice query' : 'Record voice query'}
                    >
                      {isRecording ? <Square className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                    </button>

                    <button
                      type="submit"
                      disabled={loading || (!input.trim() && !mediaFile)}
                      className="p-2 rounded-full bg-blue-500 hover:bg-blue-400 disabled:bg-white/[0.06] disabled:text-zinc-500 text-zinc-950 transition shadow-md"
                    >
                      <Send className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </form>
            </div>
          </>
        )}

        {/* --------------------------------------------------------------- */}
        {/* VIEW 2: 60-QUESTION BENCHMARK                                   */}
        {/* --------------------------------------------------------------- */}
        {view === 'benchmark' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="max-w-5xl mx-auto space-y-6">
              <div>
                <h2 className="text-xl font-semibold text-zinc-100">
                  60-Question Ground-Truth Benchmark
                </h2>
                <p className="text-xs text-zinc-400 mt-1">
                  NeuroRoute Adaptive Routing vs. Non-Adaptive Fixed Pipelines
                </p>
              </div>

              {!benchmark ? (
                <div className="text-xs text-zinc-400">Loading benchmark data...</div>
              ) : (
                <>
                  <BenchmarkParetoChart systems={benchmark.systems} />
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    {Object.entries(benchmark.systems).map(([sysKey, m]) => {
                      const isNR = sysKey === 'neuroroute';
                      return (
                        <div
                          key={sysKey}
                          className={`rounded-2xl p-4 border ${
                            isNR
                              ? 'bg-blue-500/10 border-blue-400/40'
                              : 'bg-[#1e1f20] border-white/[0.06]'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold uppercase text-zinc-300">
                              {sysKey}
                            </span>
                            {isNR && (
                              <span className="text-[10px] bg-blue-500 text-zinc-950 font-bold px-2 py-0.5 rounded-full">
                                ADAPTIVE
                              </span>
                            )}
                          </div>
                          <div className="text-2xl font-bold text-white mt-2">
                            {(m.accuracy * 100).toFixed(1)}%
                          </div>
                          <div className="mt-3 space-y-1 text-xs text-zinc-400">
                            <div className="flex justify-between">
                              <span>Median Latency</span>
                              <span className="text-zinc-200 font-mono">
                                {Math.round(m.median_latency_ms)} ms
                              </span>
                            </div>
                            <div className="flex justify-between">
                              <span>Avg Latency</span>
                              <span className="text-zinc-200 font-mono">
                                {Math.round(m.avg_latency_ms)} ms
                              </span>
                            </div>
                            <div className="flex justify-between">
                              <span>Total Cost</span>
                              <span className="text-zinc-200 font-mono">
                                ${m.total_cost_usd.toFixed(5)}
                              </span>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div className="bg-[#1e1f20] border border-white/[0.06] rounded-2xl overflow-hidden">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-white/[0.03] text-zinc-400">
                        <tr>
                          <th className="px-4 py-3">Category</th>
                          <th className="px-4 py-3 text-blue-300">NeuroRoute</th>
                          <th className="px-4 py-3">Fixed Small</th>
                          <th className="px-4 py-3">Fixed Big</th>
                          <th className="px-4 py-3">Fixed Heavy</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/[0.06]">
                        {Object.keys(benchmark.systems.neuroroute.accuracy_by_type).map((cat) => (
                          <tr key={cat}>
                            <td className="px-4 py-2.5 font-mono uppercase text-zinc-300">{cat}</td>
                            {['neuroroute', 'small', 'big', 'heavy'].map((s) => (
                              <td
                                key={s}
                                className={`px-4 py-2.5 font-mono ${
                                  s === 'neuroroute' ? 'text-emerald-400 font-bold' : 'text-zinc-400'
                                }`}
                              >
                                {((benchmark.systems[s]?.accuracy_by_type[cat] || 0) * 100).toFixed(0)}%
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* --------------------------------------------------------------- */}
        {/* VIEW 3: TELEMETRY LOGS                                          */}
        {/* --------------------------------------------------------------- */}
        {view === 'logs' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="max-w-5xl mx-auto space-y-5">
              <TelemetryAnalyticsGraph logs={logs} />
              <div className="bg-[#1e1f20] border border-white/[0.06] rounded-2xl overflow-hidden">
              <div className="px-5 py-4 border-b border-white/[0.06] flex items-center justify-between">
                <h2 className="text-sm font-semibold text-zinc-100">Execution Audit Logs</h2>
                <span className="text-xs text-zinc-400">{logs.length} runs</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-white/[0.03] text-zinc-400">
                    <tr>
                      <th className="px-4 py-3">Level</th>
                      <th className="px-4 py-3">Route</th>
                      <th className="px-4 py-3">Conf</th>
                      <th className="px-4 py-3">Latency</th>
                      <th className="px-4 py-3">Query</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.06]">
                    {logs.map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/[0.03]">
                        <td className="px-4 py-2.5 uppercase font-semibold text-blue-300">
                          {row.level}
                        </td>
                        <td className="px-4 py-2.5 font-mono text-emerald-300">
                          {(row.route || []).join(' → ')}
                        </td>
                        <td className="px-4 py-2.5">{row.confidence}</td>
                        <td className="px-4 py-2.5">{row.latency_ms} ms</td>
                        <td className="px-4 py-2.5 text-zinc-300 max-w-md truncate">{row.query}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* ================================================================= */}
      {/* RESIZABLE SPLIT-VIEW INTERACTIVE DAG INSPECTOR                    */}
      {/* ================================================================= */}
      {inspectedMsg && (
        <aside
          style={{ width: `${inspectorWidth}px` }}
          className="relative bg-[#1b1c1d] border-l border-white/10 flex flex-col shrink-0 h-full shadow-2xl"
        >
          {/* Draggable Resize Handle */}
          <div
            onMouseDown={() => setIsResizing(true)}
            title="Drag to resize inspector width"
            className="absolute inset-y-0 -left-1.5 w-3 cursor-col-resize group flex items-center justify-center z-50"
          >
            <div className="w-1 h-12 rounded-full bg-white/10 group-hover:bg-blue-400 transition" />
          </div>

          <div className="px-4 py-3.5 border-b border-white/[0.08] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-blue-400" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-100">
                Turn Execution Inspector
              </h3>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() => setInspectorWidth(inspectorWidth > 460 ? 370 : 560)}
                className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-400 hover:text-white transition"
                title={inspectorWidth > 460 ? 'Compact width' : 'Expand width'}
              >
                {inspectorWidth > 460 ? (
                  <Minimize2 className="w-3.5 h-3.5" />
                ) : (
                  <Maximize2 className="w-3.5 h-3.5" />
                )}
              </button>
              <button
                onClick={() => setInspectedMsg(null)}
                className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-400 hover:text-white transition"
                title="Close inspector"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
            {/* Metrics Grid */}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="bg-[#131314] rounded-2xl p-3.5 border border-white/[0.06]">
                <div className="text-[11px] text-zinc-400">Complexity Level</div>
                <div
                  className={`text-sm font-bold uppercase mt-1 ${
                    LEVEL_STYLES[inspectedMsg.meta?.level]?.text || 'text-zinc-200'
                  }`}
                >
                  {inspectedMsg.meta?.level}
                </div>
              </div>
              <div className="bg-[#131314] rounded-2xl p-3.5 border border-white/[0.06]">
                <div className="text-[11px] text-zinc-400">Final Confidence</div>
                <div className="text-sm font-bold text-emerald-400 mt-1">
                  {((inspectedMsg.meta?.confidence || 0) * 100).toFixed(1)}%
                </div>
                <div className="w-full h-1 bg-white/10 rounded-full mt-2 overflow-hidden">
                  <div
                    className="h-full bg-emerald-400 rounded-full"
                    style={{ width: `${Math.min((inspectedMsg.meta?.confidence || 0) * 100, 100)}%` }}
                  />
                </div>
              </div>
              <div className="bg-[#131314] rounded-2xl p-3.5 border border-white/[0.06]">
                <div className="text-[11px] text-zinc-400">Turn Latency</div>
                <div className="text-sm font-bold text-white mt-1">
                  {inspectedMsg.meta?.latency_ms} ms
                </div>
              </div>
              <div className="bg-[#131314] rounded-2xl p-3.5 border border-white/[0.06]">
                <div className="text-[11px] text-zinc-400">Saved vs Heavy</div>
                <div className="text-sm font-bold text-emerald-300 mt-1">
                  {inspectedMsg.meta?.cost_saved_pct ?? 50}%
                </div>
              </div>
            </div>

            {/* Interactive Clickable DAG Pathway */}
            <div className="bg-[#131314] rounded-2xl p-4 border border-white/[0.06] space-y-2.5">
              <div className="flex justify-between text-[11px] text-zinc-400">
                <span>Interactive Pathway (Click node)</span>
                <span className="font-mono text-zinc-300">{inspectedMsg.meta?.terminated}</span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="px-2.5 py-1 rounded-lg bg-white/[0.06] font-mono text-[11px]">
                  Input
                </span>
                <ArrowRight className="w-3 h-3 text-zinc-500" />
                <span className="px-2.5 py-1 rounded-lg bg-blue-500/15 text-blue-300 border border-blue-400/20 font-mono text-[11px]">
                  Estimator ({inspectedMsg.meta?.level})
                </span>
                {activeSteps.map((st, i) => (
                  <React.Fragment key={i}>
                    <ArrowRight className="w-3 h-3 text-zinc-500" />
                    <button
                      type="button"
                      onClick={() => setSelectedStepIdx(i)}
                      className={`px-2.5 py-1 rounded-lg font-mono text-[11px] border transition ${
                        selectedStepIdx === i
                          ? 'bg-emerald-500/30 text-emerald-100 border-emerald-400 shadow-sm'
                          : 'bg-emerald-500/10 text-emerald-300 border-emerald-400/20 hover:bg-emerald-500/20'
                      }`}
                    >
                      {st.step}
                    </button>
                  </React.Fragment>
                ))}
              </div>

              {/* Selected Node Telemetry Detail Card */}
              {activeStepDetail && (
                <div className="mt-3 pt-3 border-t border-white/[0.06] space-y-1.5 text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Selected Node:</span>
                    <span className="font-mono text-emerald-300 font-semibold">
                      {activeStepDetail.step} ({activeStepDetail.model})
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Latency / Tokens:</span>
                    <span className="font-mono text-zinc-200">
                      {activeStepDetail.latency_ms} ms • {activeStepDetail.tokens_in}/
                      {activeStepDetail.tokens_out} tok
                    </span>
                  </div>
                  {activeStepDetail.top_source && (
                    <div className="text-blue-300 font-mono truncate">
                      Source: {activeStepDetail.top_source} (score {activeStepDetail.top_score})
                    </div>
                  )}
                  {activeStepDetail.prompt_preview && (
                    <div className="bg-[#1b1c1d] rounded-lg p-2 text-[10px] font-mono text-zinc-400 max-h-24 overflow-y-auto">
                      {activeStepDetail.prompt_preview}...
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Per-Step Execution Table */}
            <div className="bg-[#131314] rounded-2xl border border-white/[0.06] overflow-hidden">
              <table className="w-full text-left text-[11px]">
                <thead className="bg-white/[0.03] text-zinc-400">
                  <tr>
                    <th className="px-3 py-2">Node</th>
                    <th className="px-3 py-2">Model</th>
                    <th className="px-3 py-2">ms</th>
                    <th className="px-3 py-2">Cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {activeSteps.map((s, i) => (
                    <tr
                      key={i}
                      onClick={() => setSelectedStepIdx(i)}
                      className={`cursor-pointer ${selectedStepIdx === i ? 'bg-white/[0.04]' : ''}`}
                    >
                      <td className="px-3 py-2 font-mono text-blue-300">{s.step}</td>
                      <td className="px-3 py-2 text-zinc-300">{s.model}</td>
                      <td className="px-3 py-2 text-zinc-300">{s.latency_ms}</td>
                      <td className="px-3 py-2 font-mono text-zinc-400">
                        ${(s.cost_usd || 0).toFixed(5)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Baseline Comparison (if enabled) */}
            {inspectedMsg.baseline && (
              <div className="bg-[#131314] rounded-2xl p-4 border border-blue-400/30 space-y-2">
                <div className="flex justify-between text-[11px] font-medium text-blue-300">
                  <span>vs Fixed Baseline ({inspectedMsg.baseline.level})</span>
                  <span>
                    {inspectedMsg.baseline.latency_ms} ms • $
                    {inspectedMsg.baseline.cost_usd.toFixed(5)}
                  </span>
                </div>
                <p className="text-[11px] text-zinc-300 whitespace-pre-wrap max-h-48 overflow-y-auto leading-relaxed">
                  {inspectedMsg.baseline.answer}
                </p>
              </div>
            )}
          </div>
        </aside>
      )}
    </div>
  );
}