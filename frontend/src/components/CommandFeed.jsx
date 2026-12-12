// language: JavaScript, file: frontend/src/components/CommandFeed.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import { Bot, User, Wrench, CheckCircle2, AlertTriangle, Copy, Check, Download, Play, X } from "lucide-react";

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

function MessageBody({ text, onRunHtml }) {
  const [copiedIdx, setCopiedIdx] = useState(-1);
  const parts = String(text || "").split(/(```[\s\S]*?```|\[\[IMG:[^\]]+\]\])/g);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      {parts.map((part, i) => {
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

export default function CommandFeed({ messages = [], chip = "jarvis" }) {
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
                maxWidth: "94%",
                padding: "9px 12px",
                borderRadius: isUser ? "12px 12px 2px 12px" : "12px 12px 12px 2px",
                background: isUser ? "rgba(0, 229, 255, 0.14)" : "rgba(15, 23, 42, 0.88)",
                border: isUser ? "1px solid rgba(0, 229, 255, 0.35)" : "1px solid rgba(148, 163, 184, 0.18)",
                fontSize: 13,
                lineHeight: 1.45,
                color: "#e2f1ff",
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

              <MessageBody text={m.text} onRunHtml={(code) => setSandboxHtml(code)} />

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
}
