// language: JavaScript, file: frontend/src/components/CommandFeed.jsx, target: React 18
// VECTOR-APEX MOTOR v22.0 — ChatGPT / Gemini / Claude-Grade Rich Markdown Chat Feed
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Bot,
  User,
  Wrench,
  CheckCircle2,
  AlertTriangle,
  Copy,
  Check,
  Download,
  Play,
  X,
  Monitor,
  Search,
  Pin,
  Volume2,
  RotateCcw,
  FileDown,
  Pencil,
  Sparkles,
  ArrowDown,
  ThumbsUp,
  ThumbsDown,
  SlidersHorizontal,
  Box,
  Gamepad2,
  Code2,
  Globe,
  Scissors,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { getStoredToken, saveAndOpenProjectOnPc } from "../api.js";

const PINNED_STORAGE_KEY = "vector_apex_pinned_msgs";

function loadPinnedSet() {
  try {
    const arr = JSON.parse(localStorage.getItem(PINNED_STORAGE_KEY) || "[]");
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
}

function getMessagePinKey(m, idx) {
  return `${m?.role || "msg"}:${idx}:${String(m?.text || "").slice(0, 36)}`;
}

function downloadCodeSnippet(lang, code) {
  const extMap = {
    python: "py", py: "py", javascript: "js", js: "js", jsx: "jsx", ts: "ts", tsx: "tsx",
    html: "html", css: "css", cpp: "cpp", c: "c", java: "java", json: "json",
    lua: "lua", luau: "luau", gd: "gd", gdscript: "gd", sql: "sql", bash: "sh", sh: "sh",
  };
  const ext = extMap[String(lang || "").toLowerCase()] || "txt";
  const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `vector_apex_${Date.now()}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}

function exportChatMarkdown(messages, titleLabel) {
  const lines = [`# ${titleLabel} · Sohbet Kaydı`, `Tarih: ${new Date().toLocaleString("tr-TR")}`, ""];
  messages.forEach((m) => {
    const speaker = m.role === "user" ? "RIOT" : titleLabel;
    lines.push(`## ${speaker}`, String(m.text || ""), "");
  });
  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `vector_apex_motor_${Date.now()}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}

// Pure React Inline Markdown Tokenizer (bold, italic, inline code, links, strikethrough)
function renderInlineMd(text) {
  const tokens = String(text || "").split(
    /(`[^`\n]+`|\*\*[^*\n]+\*\*|~~[^~\n]+~~|\*[^*\n]+\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>)]+)/g
  );
  return tokens.map((tok, i) => {
    if (!tok) return null;
    if (tok.startsWith("`") && tok.endsWith("`") && tok.length > 2) {
      return (
        <code
          key={i}
          className="mono"
          style={{
            background: "rgba(56, 189, 248, 0.14)",
            border: "1px solid rgba(56, 189, 248, 0.28)",
            color: "#7dd3fc",
            padding: "1px 5px",
            borderRadius: 5,
            fontSize: "0.88em",
          }}
        >
          {tok.slice(1, -1)}
        </code>
      );
    }
    if (tok.startsWith("**") && tok.endsWith("**") && tok.length > 4) {
      return <strong key={i} style={{ color: "#f8fafc", fontWeight: 700 }}>{tok.slice(2, -2)}</strong>;
    }
    if (tok.startsWith("~~") && tok.endsWith("~~") && tok.length > 4) {
      return <del key={i} style={{ opacity: 0.65 }}>{tok.slice(2, -2)}</del>;
    }
    if (tok.startsWith("*") && tok.endsWith("*") && tok.length > 2) {
      return <em key={i} style={{ color: "#cbd5e1" }}>{tok.slice(1, -1)}</em>;
    }
    const mdLink = tok.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (mdLink) {
      return (
        <a key={i} href={mdLink[2]} target="_blank" rel="noreferrer" style={{ color: "#38bdf8", textDecoration: "underline" }}>
          {mdLink[1]}
        </a>
      );
    }
    if (/^https?:\/\//.test(tok)) {
      return (
        <a key={i} href={tok} target="_blank" rel="noreferrer" style={{ color: "#38bdf8", textDecoration: "underline", wordBreak: "break-all" }}>
          {tok}
        </a>
      );
    }
    return <React.Fragment key={i}>{tok}</React.Fragment>;
  });
}

// Block Markdown Renderer (headings, lists, tables, blockquotes, hr, paragraphs)
function MarkdownProse({ text }) {
  const lines = String(text || "").split("\n");
  const blocks = [];
  let idx = 0;

  while (idx < lines.length) {
    const line = lines[idx];
    const trimmed = line.trim();
    if (!trimmed) {
      idx++;
      continue;
    }
    // Horizontal rule
    if (/^([-*_]){3,}$/.test(trimmed)) {
      blocks.push(<hr key={`hr_${idx}`} style={{ border: "none", borderTop: "1px solid rgba(148,163,184,0.22)", margin: "6px 0" }} />);
      idx++;
      continue;
    }
    // Headings
    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      const lvl = hMatch[1].length;
      const sizes = { 1: 16.5, 2: 15, 3: 13.8, 4: 13 };
      blocks.push(
        <div
          key={`h_${idx}`}
          style={{
            fontSize: sizes[lvl] || 13.5,
            fontWeight: 800,
            color: lvl <= 2 ? "#f8fafc" : "#38bdf8",
            marginTop: idx > 0 ? 6 : 0,
            marginBottom: 2,
            letterSpacing: "0.01em",
          }}
        >
          {renderInlineMd(hMatch[2])}
        </div>
      );
      idx++;
      continue;
    }
    // Markdown Table
    if (trimmed.includes("|") && idx + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[idx + 1])) {
      const parseRow = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const headers = parseRow(line);
      idx += 2;
      const rows = [];
      while (idx < lines.length && lines[idx].trim().includes("|")) {
        rows.push(parseRow(lines[idx]));
        idx++;
      }
      blocks.push(
        <div key={`tbl_${idx}`} className="scroll-thin" style={{ overflowX: "auto", margin: "4px 0", borderRadius: 8, border: "1px solid rgba(148,163,184,0.22)" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11.5 }}>
            <thead>
              <tr style={{ background: "rgba(56, 189, 248, 0.12)" }}>
                {headers.map((h, hi) => (
                  <th key={hi} style={{ textAlign: "left", padding: "6px 9px", color: "#f8fafc", borderBottom: "1px solid rgba(148,163,184,0.25)" }}>
                    {renderInlineMd(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={ri} style={{ background: ri % 2 === 1 ? "rgba(255,255,255,0.025)" : "transparent" }}>
                  {r.map((cell, ci) => (
                    <td key={ci} style={{ padding: "5px 9px", borderBottom: "1px solid rgba(148,163,184,0.12)", color: "#cbd5e1" }}>
                      {renderInlineMd(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }
    // Blockquote
    if (trimmed.startsWith(">")) {
      const quoteLines = [];
      while (idx < lines.length && lines[idx].trim().startsWith(">")) {
        quoteLines.push(lines[idx].trim().replace(/^>\s?/, ""));
        idx++;
      }
      blocks.push(
        <div
          key={`bq_${idx}`}
          style={{
            borderLeft: "3px solid #38bdf8",
            background: "rgba(56, 189, 248, 0.08)",
            padding: "6px 10px",
            borderRadius: "0 8px 8px 0",
            color: "#cbd5e1",
            fontSize: 12.5,
          }}
        >
          {renderInlineMd(quoteLines.join(" "))}
        </div>
      );
      continue;
    }
    // Unordered or Ordered List
    if (/^([-*•]|\d+[.)])\s+/.test(trimmed)) {
      const isOrdered = /^\d+[.)]\s+/.test(trimmed);
      const items = [];
      while (idx < lines.length && /^([-*•]|\d+[.)])\s+/.test(lines[idx].trim())) {
        items.push(lines[idx].trim().replace(/^([-*•]|\d+[.)])\s+/, ""));
        idx++;
      }
      const Tag = isOrdered ? "ol" : "ul";
      blocks.push(
        <Tag key={`ls_${idx}`} style={{ margin: "2px 0", paddingLeft: 18, display: "flex", flexDirection: "column", gap: 3 }}>
          {items.map((it, ii) => (
            <li key={ii} style={{ color: "var(--text-main)", lineHeight: 1.55 }}>
              {renderInlineMd(it)}
            </li>
          ))}
        </Tag>
      );
      continue;
    }
    // Normal paragraph
    const para = [line];
    idx++;
    while (
      idx < lines.length &&
      lines[idx].trim() &&
      !/^(#{1,4}\s+|[-*•]\s+|\d+[.)]\s+|>\s?|([-*_]){3,}$)/.test(lines[idx].trim()) &&
      !(lines[idx].includes("|") && idx + 1 < lines.length && /^\s*\|?[\s:-]+\|/.test(lines[idx + 1]))
    ) {
      para.push(lines[idx]);
      idx++;
    }
    blocks.push(
      <div key={`p_${idx}`} style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>
        {renderInlineMd(para.join("\n"))}
      </div>
    );
  }
  return <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>{blocks}</div>;
}

function DiagnosticCard({ rawJson }) {
  let d = null;
  try {
    d = JSON.parse(rawJson);
  } catch {}
  if (!d) return null;
  const bar = (label, val, max, unit, warnAt) => {
    const pct = Math.max(4, Math.min(100, Math.round((Number(val || 0) / max) * 100)));
    const hot = Number(val || 0) >= warnAt;
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5 }}>
          <span style={{ color: "var(--text-dim)" }}>{label}</span>
          <span className="mono" style={{ color: hot ? "#ff4d6d" : "var(--text-bright)", fontWeight: 700 }}>
            {val}{unit}
          </span>
        </div>
        <div style={{ height: 5, borderRadius: 99, background: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
          <div style={{ width: `${pct}%`, height: "100%", borderRadius: 99, background: hot ? "linear-gradient(90deg,#ff6b2b,#ff1a3c)" : "linear-gradient(90deg,var(--azure),var(--cyan))", transition: "width 0.4s ease" }} />
        </div>
      </div>
    );
  };
  return (
    <div style={{ borderRadius: 14, padding: "10px 12px", border: "1px solid var(--border-bright)", background: "rgba(3, 10, 24, 0.88)", display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span className="mono" style={{ fontSize: 11, fontWeight: 800, color: "var(--cyan)", letterSpacing: "0.08em" }}>
          ⚡ SİSTEM TEŞHİSİ · {d.platform || "SİSTEM"}
        </span>
        {d.ping_ms != null && (
          <span className="hud-badge" style={{ fontSize: 9.5, padding: "2px 7px", color: d.ping_ms >= 80 ? "#ff6b6b" : "#10ffb0" }}>
            PING {d.ping_ms >= 0 ? `${d.ping_ms} ms` : "YOK"}
          </span>
        )}
      </div>
      {d.temp_c != null && bar("Sıcaklık", d.temp_c, 55, "°C", 40)}
      {d.cpu_pct != null && bar("İşlemci (CPU)", d.cpu_pct, 100, "%", 80)}
      {d.ram_pct != null && bar("Bellek (RAM)", d.ram_pct, 100, "%", 82)}
      {Array.isArray(d.issues) && d.issues.length > 0 && (
        <div style={{ fontSize: 11, color: "#fca5a5", display: "flex", flexDirection: "column", gap: 2 }}>
          {d.issues.map((it, idx) => <div key={idx}>• {it}</div>)}
        </div>
      )}
      {Array.isArray(d.actions) && d.actions.length > 0 && (
        <div style={{ fontSize: 11, color: "#6ee7b7", display: "flex", flexDirection: "column", gap: 2 }}>
          {d.actions.map((ac, idx) => <div key={idx}>✓ {ac}</div>)}
        </div>
      )}
    </div>
  );
}

function MessageBody({ text, onRunHtml, pcOnline = false }) {
  const [copiedIdx, setCopiedIdx] = useState(-1);
  const [pcSavedIdx, setPcSavedIdx] = useState(-1);
  const [pcSaveErrIdx, setPcSaveErrIdx] = useState(-1);
  const [collapsedMap, setCollapsedMap] = useState({});
  const canSendToPc = pcOnline || Boolean(getStoredToken());
  const parts = String(text || "").split(/(```[\s\S]*?```|\[\[IMG:[^\]]+\]\]|\[\[DIAG:\{[\s\S]*?\}\]\])/g);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {parts.map((part, i) => {
        if (part.startsWith("[[DIAG:") && part.endsWith("]]")) {
          return <DiagnosticCard key={i} rawJson={part.slice(7, -2)} />;
        }
        if (part.startsWith("[[IMG:") && part.endsWith("]]")) {
          const imgUrl = part.slice(6, -2).trim();
          return (
            <div key={i} style={{ borderRadius: 14, overflow: "hidden", border: "1px solid var(--border-hud)", background: "rgba(2,6,18,0.85)" }}>
              <img src={imgUrl} alt="VECTOR-APEX Görsel" style={{ width: "100%", maxHeight: 320, objectFit: "cover", display: "block" }} loading="lazy" />
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "6px 10px", fontSize: 10.5 }}>
                <span className="mono" style={{ color: "var(--text-bright)" }}>VECTOR-APEX GÖRSEL MOTORU</span>
                <a href={imgUrl} target="_blank" rel="noreferrer" download="vector_apex_art.jpg" style={{ color: "var(--cyan)", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <Download size={11} /> Kaydet
                </a>
              </div>
            </div>
          );
        }
        if (part.startsWith("```") && part.endsWith("```")) {
          const inner = part.slice(3, -3);
          const firstNl = inner.indexOf("\n");
          const lang = firstNl > 0 ? inner.slice(0, firstNl).trim() : "code";
          const code = firstNl > 0 ? inner.slice(firstNl + 1) : inner;
          const lineCount = code.split("\n").length;
          const canRun = /^(html|svg|htm)$/i.test(lang) || code.includes("<html") || code.includes("<canvas");
          return (
            <div
              key={i}
              style={{
                background: "#070b14",
                border: "1px solid rgba(148, 163, 184, 0.24)",
                borderRadius: 12,
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 6,
                  padding: "6px 11px",
                  background: "rgba(15, 23, 42, 0.92)",
                  borderBottom: "1px solid rgba(148, 163, 184, 0.16)",
                  fontSize: 10.5,
                  color: "#cbd5e1",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                  <span className="mono" style={{ fontWeight: 700, color: "#38bdf8", textTransform: "uppercase" }}>{lang || "code"}</span>
                  <span className="mono" style={{ opacity: 0.65, fontSize: 9.5 }}>{lineCount} satır</span>
                  {lineCount > 22 && (
                    <button
                      type="button"
                      onClick={() => setCollapsedMap((p) => ({ ...p, [i]: !p[i] }))}
                      style={{
                        background: "rgba(148,163,184,0.12)",
                        border: "1px solid rgba(148,163,184,0.22)",
                        borderRadius: 999,
                        padding: "1px 7px",
                        color: "#cbd5e1",
                        cursor: "pointer",
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 2,
                        fontSize: 9.5,
                      }}
                    >
                      {collapsedMap[i] ? <ChevronDown size={10} /> : <ChevronUp size={10} />}
                      {collapsedMap[i] ? "Aç" : "Daralt"}
                    </button>
                  )}
                </div>
                <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
                  {canRun && onRunHtml && (
                    <button
                      type="button"
                      onClick={() => onRunHtml(code)}
                      style={{
                        background: "rgba(16, 255, 176, 0.14)",
                        border: "1px solid rgba(16, 255, 176, 0.45)",
                        borderRadius: 999,
                        padding: "2px 9px",
                        color: "#10ffb0",
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        gap: 3,
                        fontSize: 10,
                        fontWeight: 700,
                      }}
                    >
                      <Play size={10} /> Çalıştır
                    </button>
                  )}
                  {canSendToPc && (
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const res = await saveAndOpenProjectOnPc(lang, code);
                          if (res?.ok) {
                            setPcSavedIdx(i);
                            setTimeout(() => setPcSavedIdx(-1), 2200);
                          } else {
                            setPcSaveErrIdx(i);
                            setTimeout(() => setPcSaveErrIdx(-1), 2200);
                          }
                        } catch {
                          setPcSaveErrIdx(i);
                          setTimeout(() => setPcSaveErrIdx(-1), 2200);
                        }
                      }}
                      style={{
                        background: "rgba(56, 189, 248, 0.12)",
                        border: "1px solid rgba(56, 189, 248, 0.4)",
                        borderRadius: 999,
                        padding: "2px 8px",
                        color: pcSavedIdx === i ? "#10ffb0" : pcSaveErrIdx === i ? "#fb7185" : "#38bdf8",
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        gap: 3,
                        fontSize: 10,
                        fontWeight: 700,
                      }}
                    >
                      <Monitor size={10} /> {pcSavedIdx === i ? "PC'de Açıldı ✓" : pcSaveErrIdx === i ? "PC Kapalı" : "PC'de Aç"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => downloadCodeSnippet(lang, code)}
                    style={{ background: "transparent", border: "none", color: "#94a3b8", cursor: "pointer", display: "flex", alignItems: "center", gap: 3, fontSize: 10 }}
                  >
                    <Download size={11} /> İndir
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard?.writeText(code);
                      setCopiedIdx(i);
                      setTimeout(() => setCopiedIdx(-1), 1600);
                    }}
                    style={{ background: "transparent", border: "none", color: "#38bdf8", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, fontSize: 10, fontWeight: 700 }}
                  >
                    {copiedIdx === i ? <Check size={11} color="#10ffb0" /> : <Copy size={11} />}
                    {copiedIdx === i ? "Kopyalandı" : "Kopyala"}
                  </button>
                </div>
              </div>
              {!collapsedMap[i] && (
                <pre
                  className="mono scroll-thin"
                  style={{
                    margin: 0,
                    padding: "10px 12px",
                    fontSize: 11.5,
                    lineHeight: 1.5,
                    color: "#e2f1ff",
                    overflowX: "auto",
                    maxHeight: 340,
                  }}
                >
                  {code}
                </pre>
              )}
            </div>
          );
        }
        return part.trim() ? <MarkdownProse key={i} text={part.trim()} /> : null;
      })}
    </div>
  );
}

function ThinkingBubble() {
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    const t0 = Date.now();
    const id = setInterval(() => setSecs(((Date.now() - t0) / 1000).toFixed(1)), 200);
    return () => clearInterval(id);
  }, []);
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "10px 14px",
        borderRadius: 14,
        background: "rgba(14, 24, 42, 0.72)",
        border: "1px solid rgba(56, 189, 248, 0.35)",
        alignSelf: "flex-start",
      }}
    >
      <Sparkles size={14} color="#38bdf8" />
      <span className="mono" style={{ fontSize: 11.5, color: "#e2e8f0", fontWeight: 600 }}>
        VECTOR-APEX MOTOR düşünüyor...
      </span>
      <span className="mono" style={{ fontSize: 10.5, color: "#38bdf8" }}>{secs}s</span>
    </div>
  );
}

const STARTER_CARDS = [
  { Icon: Box, title: "Blender 3D Yap", prompt: "/blender Siberpunk zırhlı savaşçı, yürüyüş animasyonlu, karanlık sinema stüdyosu" },
  { Icon: Gamepad2, title: "3D Oyun Üret", prompt: "/oyun Gece yağmurlu şehirde neon ışıklar altında 3D araba yarışı" },
  { Icon: Code2, title: "Kod & Mimari", prompt: "/derin Modern, yüksek performanslı tam çalışan kod mimarisi yaz" },
  { Icon: Globe, title: "Web Sayfası Oku", prompt: "/oku https://github.com/berkekarabulut19-collab/vector-os" },
];

function buildFollowUpChips(lastAssistantText = "") {
  const txt = String(lastAssistantText || "");
  if (!txt || txt.length < 30) return [];
  if (txt.includes("```")) {
    return [
      { label: "Optimize et", prompt: "Az önceki kodu hız ve bellek açısından optimize edip temiz halini ver." },
      { label: "Hata & edge-case tara", prompt: "Az önceki kodda olası bug, edge-case veya güvenlik açığı varsa tespit edip düzelt." },
      { label: "Kısaca açıkla", prompt: "Az önceki kodun kritik parçalarını 4 kısa maddede özetle." },
    ];
  }
  if (/(blender|3d|glb|pbr|three\.js|oyun|animasyon)/i.test(txt)) {
    return [
      { label: "Daha gerçekçi yap", prompt: "Bunu fotogerçekçi HDRI, PBR materyal ve ışık detayıyla bir üst seviyeye çıkar." },
      { label: "Adım adım uygula", prompt: "Bunu doğrudan uygulanabilir somut adımlar ve tam kodla hazırla." },
      { label: "Alternatif öner", prompt: "Bunun için daha hızlı veya daha yüksek kaliteli 2 alternatif yaklaşım öner." },
    ];
  }
  return [
    { label: "Özetle", prompt: "Az önceki yanıtı 3 net maddede özetle." },
    { label: "Somut örnek ver", prompt: "Bunu gerçek bir örnekle göster." },
    { label: "Uygulama planı çıkar", prompt: "Bunu hemen uygulamak için kısa adım adım plan çıkar." },
  ];
}

const CommandFeed = React.memo(function CommandFeed({
  messages = [],
  chip = "jarvis",
  pcOnline = false,
  isThinking = false,
  onRegenerate = null,
  onSpeakText = null,
  onEditPrompt = null,
  onEditAndResend = null,
  onQuickPrompt = null,
  onTruncateMessages = null,
  modelLabel = "VECTOR-APEX MOTOR",
}) {
  const motorLabel = chip === "ultron" ? "VECTOR-APEX · VOID" : chip === "friday" ? "VECTOR-APEX · NOVA" : modelLabel;
  const scrollRef = useRef(null);
  const endRef = useRef(null);
  const userScrolledUpRef = useRef(false);
  const [sandboxHtml, setSandboxHtml] = useState("");
  const [showToolsBar, setShowToolsBar] = useState(false);
  const [query, setQuery] = useState("");
  const [filterMode, setFilterMode] = useState("all");
  const [pinnedKeys, setPinnedKeys] = useState(loadPinnedSet);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState(-1);
  const [votes, setVotes] = useState({});
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const [editingIdx, setEditingIdx] = useState(-1);
  const [editingText, setEditingText] = useState("");
  const lastMsgTextLen = messages.length ? String(messages[messages.length - 1]?.text || "").length : 0;

  useEffect(() => {
    if (!query && filterMode === "all" && !userScrolledUpRef.current) {
      endRef.current?.scrollIntoView({ behavior: isThinking ? "auto" : "smooth" });
    }
  }, [messages.length, lastMsgTextLen, isThinking, query, filterMode]);

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const farUp = distFromBottom > 120;
    userScrolledUpRef.current = farUp;
    setShowScrollBtn(farUp);
  };

  const togglePin = (key) => {
    setPinnedKeys((prev) => {
      const next = prev.includes(key) ? prev.filter((k) => k !== key) : [...prev.slice(-49), key];
      try { localStorage.setItem(PINNED_STORAGE_KEY, JSON.stringify(next)); } catch {}
      return next;
    });
  };

  const handleSpeak = (txt) => {
    const clean = String(txt || "").replace(/```[\s\S]*?```/g, " Kod bloğu.").replace(/[#*_`>]/g, "").slice(0, 700);
    if (onSpeakText) {
      onSpeakText(clean);
      return;
    }
    try {
      window.speechSynthesis?.cancel();
      const u = new SpeechSynthesisUtterance(clean);
      u.lang = "tr-TR";
      window.speechSynthesis?.speak(u);
    } catch {}
  };

  const indexed = useMemo(
    () => messages.map((m, idx) => ({ m, idx, pinKey: getMessagePinKey(m, idx) })),
    [messages]
  );

  const visibleMessages = useMemo(() => {
    const q = query.trim().toLowerCase();
    return indexed.filter(({ m, pinKey }) => {
      const txt = String(m.text || "");
      if (filterMode === "code" && !txt.includes("```")) return false;
      if (filterMode === "img" && !txt.includes("[[IMG:")) return false;
      if (filterMode === "pinned" && !pinnedKeys.includes(pinKey)) return false;
      if (q && !txt.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [indexed, query, filterMode, pinnedKeys]);

  const findPrevUserPrompt = (assistantIdx) => {
    for (let j = assistantIdx - 1; j >= 0; j--) {
      if (messages[j]?.role === "user" && messages[j]?.text) return String(messages[j].text);
    }
    return "";
  };

  return (
    <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", gap: 6, position: "relative" }}>
      {/* Ultra-Clean Minimal Search/Export Toggle Header (ChatGPT/Claude feel) */}
      {messages.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 5, flexShrink: 0 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <div className="mono" style={{ fontSize: 10, color: "#64748b" }}>
              {messages.length} mesaj · {pinnedKeys.length} sabitli
            </div>
            <div style={{ display: "flex", gap: 5 }}>
              <button
                type="button"
                className={`hud-btn ${showToolsBar || query || filterMode !== "all" ? "active" : ""}`}
                style={{ padding: "3px 8px", fontSize: 10, borderRadius: 999 }}
                onClick={() => setShowToolsBar((v) => !v)}
              >
                <SlidersHorizontal size={10} /> Ara &amp; Filtre
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "3px 8px", fontSize: 10, borderRadius: 999 }}
                onClick={() => exportChatMarkdown(messages, motorLabel)}
                title="Sohbeti Markdown (.md) indir"
              >
                <FileDown size={10} /> .md
              </button>
            </div>
          </div>

          {showToolsBar && (
            <div style={{ display: "flex", flexDirection: "column", gap: 5, padding: "6px 8px", borderRadius: 10, background: "rgba(6, 13, 24, 0.72)", border: "1px solid var(--border-hud)" }}>
              <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
                <Search size={11} style={{ position: "absolute", left: 8, color: "#64748b", pointerEvents: "none" }} />
                <input
                  className="hud-input"
                  style={{ padding: "4px 8px 4px 25px", fontSize: 11, width: "100%" }}
                  placeholder="Sohbette ara..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>
              <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                {[
                  { id: "all", label: `Tümü (${messages.length})` },
                  { id: "code", label: "Kod" },
                  { id: "img", label: "Görsel" },
                  { id: "pinned", label: `Sabitli (${pinnedKeys.length})` },
                ].map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    className={`hud-btn ${filterMode === f.id ? "active" : ""}`}
                    style={{ padding: "2px 8px", fontSize: 9.5, borderRadius: 999 }}
                    onClick={() => setFilterMode(f.id)}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Scrollable ChatGPT / Claude Conversation Stream */}
      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="scroll-thin"
        style={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          gap: 14,
          paddingRight: 4,
          paddingBottom: 12,
          overflowY: "auto",
        }}
      >
        {messages.length === 0 && !isThinking && (
          <div style={{ margin: "auto 0", display: "flex", flexDirection: "column", alignItems: "center", gap: 18, padding: "20px 8px" }}>
            <div style={{ textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: 14,
                  background: "rgba(56, 189, 248, 0.12)",
                  border: "1px solid rgba(56, 189, 248, 0.35)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <Sparkles size={20} color="#38bdf8" />
              </div>
              <div style={{ fontSize: 19, fontWeight: 700, color: "#f8fafc", letterSpacing: "-0.01em" }}>
                Ne inşa edelim?
              </div>
              <div style={{ fontSize: 12, color: "#64748b" }}>
                VECTOR-APEX MOTOR hazır
              </div>
            </div>

            {onQuickPrompt && (
              <div style={{ width: "100%", maxWidth: 360, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                {STARTER_CARDS.map(({ Icon, title, prompt }) => (
                  <button
                    key={title}
                    type="button"
                    onClick={() => onQuickPrompt(prompt)}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      padding: "10px 12px",
                      borderRadius: 12,
                      border: "1px solid rgba(148, 163, 184, 0.16)",
                      background: "rgba(15, 23, 42, 0.45)",
                      color: "#e2e8f0",
                      cursor: "pointer",
                      fontSize: 12,
                      fontWeight: 600,
                      textAlign: "left",
                      transition: "border-color 0.15s ease, background 0.15s ease",
                    }}
                  >
                    <Icon size={14} color="#38bdf8" style={{ flexShrink: 0 }} />
                    <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{title}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {messages.length > 0 && visibleMessages.length === 0 && (
          <div style={{ textAlign: "center", color: "#64748b", fontSize: 12, padding: "24px 12px" }}>
            Arama veya filtreye uygun mesaj bulunamadı.
          </div>
        )}

        {visibleMessages.map(({ m, idx, pinKey }) => {
          const isUser = m.role === "user";
          const isPinned = pinnedKeys.includes(pinKey);
          const prevPrompt = !isUser ? findPrevUserPrompt(idx) : "";
          const wordCount = String(m.text || "").trim().split(/\s+/).filter(Boolean).length;
          const timeLabel = m.ts ? new Date(m.ts).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }) : "";
          return (
            <div
              key={idx}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: isUser ? "flex-end" : "flex-start",
                gap: 4,
              }}
            >
              <div
                style={{
                  maxWidth: isUser ? "86%" : "100%",
                  width: isUser ? "auto" : "100%",
                  padding: isUser ? "10px 14px" : "11px 14px",
                  borderRadius: isUser ? "18px 18px 4px 18px" : "14px",
                  background: isUser
                    ? "linear-gradient(135deg, rgba(14, 116, 144, 0.34), rgba(37, 99, 235, 0.26))"
                    : isPinned
                    ? "rgba(245, 158, 11, 0.08)"
                    : "rgba(15, 23, 42, 0.56)",
                  border: isUser
                    ? "1px solid rgba(56, 189, 248, 0.45)"
                    : isPinned
                    ? "1px solid rgba(251, 191, 36, 0.45)"
                    : "1px solid rgba(148, 163, 184, 0.14)",
                  fontSize: 13.5,
                  lineHeight: 1.6,
                  color: "#f1f5f9",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    fontSize: 10,
                    fontWeight: 700,
                    letterSpacing: "0.06em",
                    color: isUser ? "#7dd3fc" : "#38bdf8",
                    marginBottom: 5,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    {isUser ? <User size={11} /> : <Bot size={12} />}
                    <span>{isUser ? "RIOT" : motorLabel}</span>
                    {timeLabel && <span style={{ color: "#64748b", fontWeight: 500 }}>{timeLabel}</span>}
                    {!isUser && wordCount > 12 && (
                      <span className="mono" style={{ color: "#64748b", fontSize: 9, fontWeight: 500 }}>
                        {wordCount} kelime
                      </span>
                    )}
                    {isPinned && <span style={{ color: "#fbbf24" }}>★</span>}
                  </div>
                </div>

                {editingIdx === idx && isUser ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <textarea
                      rows={3}
                      className="hud-input"
                      style={{ width: "100%", fontSize: 13, padding: "7px 9px", resize: "vertical" }}
                      value={editingText}
                      onChange={(e) => setEditingText(e.target.value)}
                      autoFocus
                    />
                    <div style={{ display: "flex", justifyContent: "flex-end", gap: 6 }}>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "4px 10px", fontSize: 10.5, borderRadius: 999 }}
                        onClick={() => setEditingIdx(-1)}
                      >
                        Vazgeç
                      </button>
                      <button
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "4px 11px", fontSize: 10.5, borderRadius: 999 }}
                        onClick={() => {
                          const trimmed = editingText.trim();
                          setEditingIdx(-1);
                          if (!trimmed) return;
                          if (onEditAndResend) onEditAndResend(idx, trimmed);
                          else onEditPrompt?.(trimmed);
                        }}
                      >
                        Kaydet &amp; Gönder
                      </button>
                    </div>
                  </div>
                ) : (
                  <MessageBody text={m.text} pcOnline={pcOnline} onRunHtml={(code) => setSandboxHtml(code)} />
                )}

                {Array.isArray(m.tools) && m.tools.length > 0 && (
                  <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 5 }}>
                    {m.tools.map((t, ti) => (
                      <div
                        key={ti}
                        className="mono"
                        style={{
                          fontSize: 10,
                          padding: "6px 9px",
                          borderRadius: 8,
                          background: "rgba(2, 6, 23, 0.78)",
                          border: "1px solid rgba(56, 189, 248, 0.22)",
                          color: "#94a3b8",
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: 5, color: "#38bdf8" }}>
                          <Wrench size={11} />
                          <span>{t.tool}</span>
                          {t.result?.ok !== false ? <CheckCircle2 size={11} color="#10b981" /> : <AlertTriangle size={11} color="#f59e0b" />}
                        </div>
                        {t.result?.path && <div style={{ marginTop: 3, color: "#6ee7b7" }}>Dosya: {t.result.path}</div>}
                        {t.result?.job_id && <div style={{ marginTop: 3, color: "#7dd3fc" }}>Otonom İş: {t.result.job_id}</div>}
                        {t.result?.url && t.tool === "capture_screenshot" && (
                          <img src={t.result.url} alt="Screenshot" style={{ width: "100%", borderRadius: 6, marginTop: 6, border: "1px solid rgba(56,189,248,0.25)" }} />
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {/* Touch-Friendly Bottom Action Bar (ChatGPT / Claude Standard) */}
                {editingIdx !== idx && (
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      flexWrap: "wrap",
                      gap: 4,
                      marginTop: 7,
                      paddingTop: 5,
                      borderTop: "1px solid rgba(148, 163, 184, 0.1)",
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(String(m.text || ""));
                        setCopiedMsgIdx(idx);
                        setTimeout(() => setCopiedMsgIdx(-1), 1500);
                      }}
                      style={{
                        background: "transparent",
                        border: "none",
                        color: copiedMsgIdx === idx ? "#10ffb0" : "#94a3b8",
                        cursor: "pointer",
                        padding: "3px 6px",
                        borderRadius: 8,
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 4,
                        fontSize: 10.5,
                      }}
                      title="Kopyala"
                    >
                      {copiedMsgIdx === idx ? <Check size={12} color="#10ffb0" /> : <Copy size={12} />}
                      <span>{copiedMsgIdx === idx ? "Kopyalandı" : "Kopyala"}</span>
                    </button>

                    {isUser && (onEditAndResend || onEditPrompt) && (
                      <button
                        type="button"
                        onClick={() => {
                          if (onEditAndResend) {
                            setEditingIdx(idx);
                            setEditingText(String(m.text || ""));
                          } else {
                            onEditPrompt?.(String(m.text || ""));
                          }
                        }}
                        style={{ background: "transparent", border: "none", color: "#94a3b8", cursor: "pointer", padding: "3px 6px", borderRadius: 8, display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10.5 }}
                        title="Düzenle ve Yeniden Gönder"
                      >
                        <Pencil size={11.5} />
                        <span>Düzenle</span>
                      </button>
                    )}

                    {!isUser && (
                      <>
                        <button
                          type="button"
                          onClick={() => handleSpeak(m.text)}
                          style={{ background: "transparent", border: "none", color: "#94a3b8", cursor: "pointer", padding: "3px 6px", borderRadius: 8, display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10.5 }}
                          title="Sesli Oku"
                        >
                          <Volume2 size={12} />
                        </button>
                        {onRegenerate && prevPrompt && (
                          <button
                            type="button"
                            onClick={() => onRegenerate(prevPrompt)}
                            style={{ background: "transparent", border: "none", color: "#38bdf8", cursor: "pointer", padding: "3px 6px", borderRadius: 8, display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10.5 }}
                            title="Yeniden Üret"
                          >
                            <RotateCcw size={11.5} />
                            <span>Tekrar</span>
                          </button>
                        )}
                      </>
                    )}

                    <button
                      type="button"
                      onClick={() => togglePin(pinKey)}
                      style={{ background: "transparent", border: "none", color: isPinned ? "#fbbf24" : "#94a3b8", cursor: "pointer", padding: "3px 6px", borderRadius: 8, display: "inline-flex", alignItems: "center" }}
                      title={isPinned ? "Sabitlemeyi Kaldır" : "Sabitle"}
                    >
                      <Pin size={11.5} />
                    </button>

                    {onTruncateMessages && idx < messages.length - 1 && (
                      <button
                        type="button"
                        onClick={() => onTruncateMessages(idx + 1)}
                        style={{ background: "transparent", border: "none", color: "#94a3b8", cursor: "pointer", padding: "3px 6px", borderRadius: 8, display: "inline-flex", alignItems: "center", gap: 3, fontSize: 10.5 }}
                        title="Bu mesajdan sonrasını sil ve buradan devam et"
                      >
                        <Scissors size={11.5} />
                      </button>
                    )}

                    {!isUser && (
                      <div style={{ marginLeft: "auto", display: "inline-flex", alignItems: "center", gap: 4 }}>
                        <button
                          type="button"
                          onClick={() => setVotes((v) => ({ ...v, [idx]: v[idx] === "up" ? null : "up" }))}
                          style={{ background: "transparent", border: "none", color: votes[idx] === "up" ? "#10b981" : "#64748b", cursor: "pointer", padding: "3px 5px", display: "inline-flex" }}
                          title="Beğen"
                        >
                          <ThumbsUp size={11.5} />
                        </button>
                        <button
                          type="button"
                          onClick={() => setVotes((v) => ({ ...v, [idx]: v[idx] === "down" ? null : "down" }))}
                          style={{ background: "transparent", border: "none", color: votes[idx] === "down" ? "#f43f5e" : "#64748b", cursor: "pointer", padding: "3px 5px", display: "inline-flex" }}
                          title="Geliştir"
                        >
                          <ThumbsDown size={11.5} />
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {/* Contextual Follow-up Suggestion Chips after latest AI reply */}
        {!isThinking &&
          !query &&
          filterMode === "all" &&
          onQuickPrompt &&
          messages.length > 0 &&
          messages[messages.length - 1]?.role === "assistant" && (() => {
            const chips = buildFollowUpChips(messages[messages.length - 1]?.text);
            if (!chips.length) return null;
            return (
              <div className="no-scrollbar" style={{ display: "flex", flexWrap: "wrap", gap: 6, paddingTop: 2 }}>
                {chips.map((c) => (
                  <button
                    key={c.label}
                    type="button"
                    onClick={() => onQuickPrompt(c.prompt)}
                    style={{
                      padding: "6px 11px",
                      borderRadius: 999,
                      border: "1px solid rgba(56, 189, 248, 0.28)",
                      background: "rgba(14, 24, 42, 0.65)",
                      color: "#cbd5e1",
                      fontSize: 11,
                      fontWeight: 600,
                      cursor: "pointer",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 5,
                    }}
                  >
                    <Sparkles size={10} color="#38bdf8" />
                    <span>{c.label}</span>
                  </button>
                ))}
              </div>
            );
          })()}

        {isThinking && <ThinkingBubble />}
        <div ref={endRef} />
      </div>

      {/* Floating Scroll-to-Bottom Pill */}
      {showScrollBtn && (
        <button
          type="button"
          onClick={() => {
            userScrolledUpRef.current = false;
            setShowScrollBtn(false);
            endRef.current?.scrollIntoView({ behavior: "smooth" });
          }}
          style={{
            position: "absolute",
            right: 12,
            bottom: 12,
            width: 32,
            height: 32,
            borderRadius: "50%",
            border: "1px solid rgba(56, 189, 248, 0.55)",
            background: "rgba(6, 14, 28, 0.92)",
            color: "#38bdf8",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
            boxShadow: "0 4px 16px rgba(0,0,0,0.5)",
          }}
          title="En alta in"
        >
          <ArrowDown size={15} />
        </button>
      )}

      {sandboxHtml && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 9999,
            background: "rgba(2, 6, 16, 0.95)",
            display: "flex",
            flexDirection: "column",
            padding: 12,
            gap: 8,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 12, color: "var(--cyan)", fontWeight: 700 }}>
              ▶ VECTOR-APEX CANLI KOD SANDBOX
            </span>
            <button type="button" className="hud-btn danger" onClick={() => setSandboxHtml("")}>
              <X size={14} /> Kapat
            </button>
          </div>
          <iframe
            title="VECTOR-APEX Sandbox"
            sandbox="allow-scripts"
            srcDoc={sandboxHtml}
            style={{ flex: 1, width: "100%", border: "1px solid var(--border-bright)", borderRadius: 14, background: "#0b1120" }}
          />
        </div>
      )}
    </div>
  );
});

export default CommandFeed;
