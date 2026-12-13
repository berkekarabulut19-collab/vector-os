// language: JavaScript, file: frontend/src/components/CommandFeed.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import { Bot, User, Wrench, CheckCircle2, AlertTriangle, Copy, Check, Download, Play, X, Monitor } from "lucide-react";
import { getStoredToken, saveAndOpenProjectOnPc } from "../api.js";

function downloadCodeSnippet(lang, code) {
  const extMap = { python: "py", py: "py", javascript: "js", js: "js", jsx: "jsx", ts: "ts", html: "html", css: "css", cpp: "cpp", c: "c", java: "java", json: "json", lua: "lua", luau: "luau", sql: "sql", bash: "sh", sh: "sh" };
  const ext = extMap[String(lang || "").toLowerCase()] || "txt";
  const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `aegis_code_${Date.now()}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}

function DiagnosticCard({ rawJson }) {
  let d = null;
  try { d = JSON.parse(rawJson); } catch {}
  if (!d) return null;
  const bar = (label, val, max, unit, warnAt) => {
    const pct = Math.max(4, Math.min(100, Math.round((Number(val || 0) / max) * 100)));
    const hot = Number(val || 0) >= warnAt;
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5 }}>
          <span style={{ color: "var(--text-dim)" }}>{label}</span>
          <span className="mono" style={{ color: hot ? "#ff4d6d" : "var(--text-bright)", fontWeight: 700 }}>{val}{unit}</span>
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
          ⚡ OYUN DOKTORU · {d.platform || "SİSTEM"}
        </span>
        {d.ping_ms != null && (
          <span className="hud-badge" style={{ fontSize: 9.5, padding: "2px 7px", color: d.ping_ms >= 80 ? "#ff6b6b" : "#10ffb0" }}>
            PING {d.ping_ms >= 0 ? `${d.ping_ms} ms` : "YOK"}
          </span>
        )}
      </div>
      {d.temp_c != null && bar("Batarya / Termal Sıcaklık", d.temp_c, 55, "°C", 40)}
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
  const canSendToPc = pcOnline || Boolean(getStoredToken());
  const parts = String(text || "").split(/(```[\s\S]*?```|\[\[IMG:[^\]]+\]\]|\[\[DIAG:\{[\s\S]*?\}\]\])/g);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      {parts.map((part, i) => {
        if (part.startsWith("[[DIAG:") && part.endsWith("]]")) {
          return <DiagnosticCard key={i} rawJson={part.slice(7, -2)} />;
        }
        if (part.startsWith("[[IMG:") && part.endsWith("]]")) {
          const imgUrl = part.slice(6, -2).trim();
          return (
            <div key={i} style={{ borderRadius: 14, overflow: "hidden", border: "1px solid var(--border-hud)", background: "rgba(2,6,18,0.85)" }}>
              <img src={imgUrl} alt="A.E.G.I.S. AI Görsel" style={{ width: "100%", maxHeight: 280, objectFit: "cover", display: "block" }} loading="lazy" />
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "6px 10px", fontSize: 10.5 }}>
                <span className="mono" style={{ color: "var(--text-bright)" }}>A.E.G.I.S. AI STUDIO</span>
                <a href={imgUrl} target="_blank" rel="noreferrer" download="aegis_ai_art.jpg" style={{ color: "var(--cyan)", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <Download size={11} /> Kaydet / Aç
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
          const canRun = /^(html|svg|htm)$/i.test(lang) || code.includes("<html") || code.includes("<canvas");
          return (
            <div
              key={i}
              style={{
                background: "rgba(2, 6, 23, 0.92)",
                border: "1px solid var(--border-hud)",
                borderRadius: 12,
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "5px 10px",
                  background: "var(--accent-glow)",
                  fontSize: 10,
                  color: "var(--text-bright)",
                }}
              >
                <span className="mono">{lang || "code"}</span>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  {canRun && onRunHtml && (
                    <button
                      type="button"
                      onClick={() => onRunHtml(code)}
                      style={{
                        background: "rgba(16, 255, 176, 0.16)",
                        border: "1px solid rgba(16, 255, 176, 0.5)",
                        borderRadius: 999,
                        padding: "2px 8px",
                        color: "#10ffb0",
                        cursor: "pointer",
                        display: "flex",
                        alignItems: "center",
                        gap: 3,
                        fontSize: 10,
                        fontWeight: 700,
                      }}
                    >
                      <Play size={10} />
                      Çalıştır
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
                        background: "rgba(56, 189, 248, 0.14)",
                        border: "1px solid rgba(56, 189, 248, 0.45)",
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
                      <Monitor size={10} />
                      {pcSavedIdx === i ? "PC'de Açıldı ✓" : pcSaveErrIdx === i ? "PC Kapalı" : "PC'de Aç"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => downloadCodeSnippet(lang, code)}
                    style={{
                      background: "transparent",
                      border: "none",
                      color: "#38bdf8",
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "center",
                      gap: 3,
                      fontSize: 10,
                    }}
                  >
                    <Download size={11} />
                    İndir
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard?.writeText(code);
                      setCopiedIdx(i);
                      setTimeout(() => setCopiedIdx(-1), 1600);
                    }}
                    style={{
                      background: "transparent",
                      border: "none",
                      color: "#00e5ff",
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "center",
                      gap: 4,
                      fontSize: 10,
                    }}
                  >
                    {copiedIdx === i ? <Check size={11} /> : <Copy size={11} />}
                    {copiedIdx === i ? "Kopyalandı" : "Kopyala"}
                  </button>
                </div>
              </div>
              <pre
                className="mono scroll-thin"
                style={{
                  margin: 0,
                  padding: "8px 10px",
                  fontSize: 11,
                  lineHeight: 1.45,
                  color: "#e2f1ff",
                  overflowX: "auto",
                  maxHeight: 240,
                }}
              >
                {code}
              </pre>
            </div>
          );
        }
        return part.trim() ? (
          <div key={i} style={{ whiteSpace: "pre-wrap" }}>
            {part.trim()}
          </div>
        ) : null;
      })}
    </div>
  );
}

const CommandFeed = React.memo(function CommandFeed({ messages = [], chip = "jarvis", pcOnline = false }) {
  const chipLabel = chip === "ultron" ? "V.O.I.D." : chip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.";
  const endRef = useRef(null);
  const [sandboxHtml, setSandboxHtml] = useState("");

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <div className="scroll-thin" style={{ flex: 1, display: "flex", flexDirection: "column", gap: 10, paddingRight: 4 }}>
      {messages.length === 0 && (
        <div style={{ textAlign: "center", color: "#64748b", fontSize: 12, padding: "28px 12px" }}>
          "Günaydın", "Kadıköy yol tarifi" veya "Feneri aç" diyerek başla.
        </div>
      )}

      {messages.map((m, idx) => {
        const isUser = m.role === "user";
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
                padding: isUser ? "9px 14px" : "6px 4px 6px 12px",
                borderRadius: isUser ? "18px 18px 4px 18px" : "0px",
                background: isUser ? "var(--accent-glow)" : "transparent",
                border: isUser ? "1px solid var(--border-bright)" : "none",
                borderLeft: isUser ? undefined : "2px solid var(--border-hud)",
                fontSize: 13.5,
                lineHeight: 1.55,
                color: "var(--text-main)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 5,
                  fontSize: 10,
                  fontWeight: 700,
                  letterSpacing: "0.08em",
                  color: isUser ? "#00e5ff" : "#38bdf8",
                  marginBottom: 4,
                }}
              >
                {isUser ? <User size={11} /> : <Bot size={11} />}
                <span>{isUser ? "RIOT" : chipLabel}</span>
              </div>

              <MessageBody text={m.text} pcOnline={pcOnline} onRunHtml={(code) => setSandboxHtml(code)} />

              {Array.isArray(m.tools) && m.tools.length > 0 && (
                <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 5 }}>
                  {m.tools.map((t, ti) => (
                    <div
                      key={ti}
                      className="mono"
                      style={{
                        fontSize: 10,
                        padding: "5px 8px",
                        borderRadius: 7,
                        background: "rgba(2, 6, 23, 0.72)",
                        border: "1px solid rgba(0, 229, 255, 0.18)",
                        color: "#94a3b8",
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 5, color: "#00e5ff" }}>
                        <Wrench size={11} />
                        <span>{t.tool}</span>
                        {t.result?.ok !== false ? (
                          <CheckCircle2 size={11} color="#10b981" />
                        ) : (
                          <AlertTriangle size={11} color="#f59e0b" />
                        )}
                      </div>
                      {t.result?.path && (
                        <div style={{ marginTop: 3, color: "#6ee7b7" }}>Dosya: {t.result.path}</div>
                      )}
                      {t.result?.url && t.tool === "capture_screenshot" && (
                        <img
                          src={t.result.url}
                          alt="Screenshot"
                          style={{
                            width: "100%",
                            borderRadius: 6,
                            marginTop: 6,
                            border: "1px solid rgba(0,229,255,0.25)",
                          }}
                        />
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        );
      })}
      <div ref={endRef} />
      {sandboxHtml && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 9999,
            background: "rgba(2, 6, 16, 0.94)",
            display: "flex",
            flexDirection: "column",
            padding: 12,
            gap: 8,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 12, color: "var(--cyan)", fontWeight: 700 }}>
              ▶ A.E.G.I.S. CANLI KOD SANDBOX
            </span>
            <button type="button" className="hud-btn danger" onClick={() => setSandboxHtml("")}>
              <X size={14} /> Kapat
            </button>
          </div>
          <iframe
            title="AEGIS Sandbox"
            sandbox="allow-scripts"
            srcDoc={sandboxHtml}
            style={{
              flex: 1,
              width: "100%",
              border: "1px solid var(--border-bright)",
              borderRadius: 14,
              background: "#0b1120",
            }}
          />
        </div>
      )}
    </div>
  );
});

export default CommandFeed;
