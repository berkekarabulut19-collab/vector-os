// language: JavaScript, file: frontend/src/components/MobileCodeStudio.jsx, target: React 18 + Android APK
import React, { useMemo, useState } from "react";
import { Code2, Copy, Check, Download, Monitor, Play, Rocket, Sparkles, X, MessageSquare } from "lucide-react";
import { getStoredToken, isVipActive, saveAndOpenProjectOnPc } from "../api.js";

const PROJECT_TYPES = [
  { id: "site", label: "🌐 Site Yap", placeholder: "Örn: Koyu cam temalı kişisel portföy ve hizmet sitesi..." },
  { id: "game", label: "🎮 Oyun Yap", placeholder: "Örn: Dokunmatik kontrolleri olan neon uzay nişancı oyunu..." },
  { id: "code", label: "🐍 Python / Kod", placeholder: "Örn: Klasörleri otomatik düzenleyen hızlı Python betiği..." },
  { id: "deck", label: "📊 Sunum", placeholder: "Örn: 6 slaytlık yapay zekâ ve siber güvenlik sunumu..." },
  { id: "three", label: "🧊 3D Sahne", placeholder: "Örn: Dönen siber kask ve neon zeminli Three.js 3D sahnesi..." },
];

const QUICK_TEMPLATES = [
  { ico: "💎", title: "Portföy Sitesi", desc: "Kişisel & vitrin", prompt: "Tek dosya, mobil uyumlu, modern cam efektli, iletişim formlu ve akıcı animasyonlu kişisel portföy web sitesi yap." },
  { ico: "🛒", title: "E-Ticaret Mağaza", desc: "Sepet & filtre", prompt: "Tek dosya, ürün kartları, canlı sepet çekmecesi ve kategori filtresi çalışan modern karanlık tema e-ticaret web sitesi yap." },
  { ico: "🎮", title: "Neon Arcade Oyun", desc: "Skor & sesli", prompt: "Tek dosya, mobilde parmak/buton ile oynanan, skor sayacı ve hızlanan dalgaları olan HTML5 Canvas neon uzay oyunu yap." },
  { ico: "🧊", title: "3D Karakter Sahnesi", desc: "Three.js 360°", prompt: "3d karakter tasarla: neon zırhlı robot başı, 360 derece döndürülebilir Three.js sahnesi." },
  { ico: "📊", title: "PDF Sunum Slaytı", desc: "6+ slayt deck", prompt: "sunum yap: Modern yapay zekâ sistemleri ve bulut mimarisi üzerine 6 slaytlık etkileşimli HTML sunum." },
  { ico: "🤖", title: "Python Otomasyon", desc: "Hazır script", prompt: "Python ile masaüstü dosyalarını uzantılarına göre otomatik kategorilere ayıran, renkli log basan temiz betik yaz." },
];

function downloadCodeFile(lang, code) {
  const extMap = { python: "py", py: "py", javascript: "js", js: "js", jsx: "jsx", ts: "ts", html: "html", css: "css", cpp: "cpp", c: "c", lua: "lua", luau: "luau", sql: "sql" };
  const ext = extMap[String(lang || "").toLowerCase()] || "txt";
  const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `aegis_studio_${Date.now()}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}

function buildStudioPrompt(kind, userPrompt) {
  const clean = String(userPrompt || "").trim();
  if (!clean) return "";
  if (kind === "site") return `Tek dosya, mobil uyumlu, modern CSS animasyonlu eksiksiz ve çalışır HTML/CSS/JS web sitesi yap (${clean}). Tüm kodu tek \`\`\`html ... \`\`\` bloğunda ver.`;
  if (kind === "game") return `Tek dosya, mobilde dokunmatik ve bilgisayarda klavye ile anında oynanan, skor sistemli eksiksiz HTML5 oyun yaz (${clean}). Tüm kodu tek \`\`\`html ... \`\`\` bloğunda ver.`;
  if (kind === "deck") return `sunum yap: ${clean}`;
  if (kind === "three") return `3d sahne tasarla: ${clean}`;
  return `Kod yaz (${clean}). Eksiksiz, çalışır ve kopyalanmaya hazır tam kodu markdown kod bloğunda ver.`;
}

export default function MobileCodeStudio({ messages = [], pcOnline = false, onSendPrompt, onOpenChat, onNotify }) {
  const [kind, setKind] = useState("site");
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [previewHtml, setPreviewHtml] = useState("");
  const [copiedId, setCopiedId] = useState(-1);
  const [pcState, setPcState] = useState({});

  const vip = isVipActive();
  const canPc = pcOnline || Boolean(getStoredToken());
  const activeType = PROJECT_TYPES.find((t) => t.id === kind) || PROJECT_TYPES[0];

  const projects = useMemo(() => {
    const out = [];
    for (let mi = messages.length - 1; mi >= 0; mi--) {
      const m = messages[mi];
      if (m?.role !== "assistant" || !m?.text) continue;
      const rx = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
      let match;
      while ((match = rx.exec(String(m.text))) !== null) {
        const lang = (match[1] || "code").trim() || "code";
        const code = String(match[2] || "").trim();
        if (code.length < 24) continue;
        const canRun = /^(html|htm|svg)$/i.test(lang) || code.includes("<html") || code.includes("<canvas");
        out.push({
          id: `${mi}_${out.length}`,
          lang,
          code,
          canRun,
          lines: code.split("\n").length,
          preview: code.split("\n").slice(0, 2).join(" ").slice(0, 95),
        });
        if (out.length >= 12) return out;
      }
    }
    return out;
  }, [messages]);

  const launchBuild = async (rawPrompt) => {
    const clean = String(rawPrompt || "").trim();
    if (!clean || busy) return;
    setBusy(true);
    onNotify?.("⚡ Stüdyo motoru kodu üretiyor...");
    try {
      await onSendPrompt?.(clean);
      setPrompt("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="scroll-thin" style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", gap: 10 }}>
      {/* Header + Tier Badge */}
      <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 9 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
            <Code2 size={15} color="var(--cyan)" />
            <span className="mono" style={{ fontSize: 12, fontWeight: 800, color: "var(--cyan)", letterSpacing: "0.1em" }}>
              SİTE & KOD STÜDYOSU
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span
              className="mono"
              style={{
                fontSize: 9.5,
                padding: "2px 8px",
                borderRadius: 999,
                fontWeight: 700,
                color: vip ? "#ffd166" : "#38bdf8",
                border: `1px solid ${vip ? "rgba(255,209,102,0.5)" : "rgba(56,189,248,0.4)"}`,
                background: vip ? "rgba(255,209,102,0.12)" : "rgba(56,189,248,0.1)",
              }}
            >
              {vip ? "👑 VIP Kodlama" : "🔒 Ücretsiz Kasa"}
            </span>
            <button type="button" className="hud-btn" style={{ padding: "3px 8px", fontSize: 10, borderRadius: 999 }} onClick={() => onOpenChat?.()}>
              <MessageSquare size={10} /> Sohbet
            </button>
          </div>
        </div>

        {/* 5 Project Type Pills */}
        <div style={{ display: "flex", gap: 5, overflowX: "auto", paddingBottom: 2 }}>
          {PROJECT_TYPES.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`hud-btn ${kind === t.id ? "active" : ""}`}
              style={{ padding: "5px 10px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
              onClick={() => setKind(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Prompt Box + Üret Button */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const built = buildStudioPrompt(kind, prompt);
            if (built) launchBuild(built);
          }}
          style={{ display: "flex", flexDirection: "column", gap: 7 }}
        >
          <textarea
            className="hud-input"
            rows={2}
            style={{ width: "100%", fontSize: 12, resize: "none", lineHeight: 1.45 }}
            placeholder={activeType.placeholder}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
          />
          <button type="submit" className="hud-btn emerald" style={{ padding: "9px 12px", fontSize: 12, fontWeight: 700, borderRadius: 12 }} disabled={busy || !prompt.trim()}>
            <Rocket size={14} /> {busy ? "Üretiliyor..." : "Tam Çalışır Kod Üret"}
          </button>
        </form>
      </div>

      {/* 1-Tap Starter Templates */}
      <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="hud-title" style={{ gap: 6 }}>
          <Sparkles size={13} color="var(--cyan)" /> TEK DOKUNUŞ HAZIR ŞABLONLAR
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 6 }}>
          {QUICK_TEMPLATES.map((tpl) => (
            <button
              key={tpl.title}
              type="button"
              className="hud-btn"
              disabled={busy}
              style={{ padding: "8px 9px", borderRadius: 12, justifyContent: "flex-start", gap: 8, textAlign: "left" }}
              onClick={() => launchBuild(tpl.prompt)}
            >
              <span style={{ fontSize: 17 }}>{tpl.ico}</span>
              <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                <span style={{ fontSize: 11, fontWeight: 700, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{tpl.title}</span>
                <span style={{ fontSize: 9.5, opacity: 0.7 }}>{tpl.desc}</span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Extracted Generated Projects Feed */}
      <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="hud-title" style={{ justifyContent: "space-between" }}>
          <span>ÜRETİLEN PROJELERİM ({projects.length})</span>
          <span className="mono" style={{ fontSize: 9.5, color: "#64748b" }}>Canlı Önizle &amp; PC</span>
        </div>
        {projects.length === 0 ? (
          <div style={{ fontSize: 11.5, color: "#64748b", padding: "12px 6px", textAlign: "center" }}>
            Yukarıdan bir site/oyun/kod üret veya hazır şablon seç — tüm projeler burada tek tıkla açılır.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
            {projects.map((p, idx) => (
              <div
                key={p.id}
                style={{
                  borderRadius: 12,
                  padding: "9px 10px",
                  background: "rgba(2, 6, 20, 0.86)",
                  border: "1px solid var(--border-hud)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 7,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="mono" style={{ fontSize: 11, fontWeight: 700, color: "var(--cyan)" }}>
                    {p.lang.toUpperCase()} · {p.lines} satır
                  </span>
                  <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    {p.canRun && (
                      <button
                        type="button"
                        className="hud-btn emerald"
                        style={{ padding: "3px 8px", fontSize: 10, borderRadius: 999 }}
                        onClick={() => setPreviewHtml(p.code)}
                      >
                        <Play size={10} /> Canlı Aç
                      </button>
                    )}
                    {canPc && (
                      <button
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "3px 8px", fontSize: 10, borderRadius: 999 }}
                        onClick={async () => {
                          try {
                            const res = await saveAndOpenProjectOnPc(p.lang, p.code);
                            setPcState((prev) => ({ ...prev, [p.id]: res?.ok ? "ok" : "err" }));
                            onNotify?.(res?.ok ? `🖥️ PC'de açıldı: ${res.filename}` : "PC çevrimdışı");
                          } catch {
                            setPcState((prev) => ({ ...prev, [p.id]: "err" }));
                            onNotify?.("PC'ye gönderilemedi");
                          }
                        }}
                      >
                        <Monitor size={10} /> {pcState[p.id] === "ok" ? "Açıldı ✓" : "PC'de Aç"}
                      </button>
                    )}
                    <button
                      type="button"
                      className="hud-btn"
                      style={{ padding: "3px 7px", fontSize: 10, borderRadius: 999 }}
                      onClick={() => downloadCodeFile(p.lang, p.code)}
                    >
                      <Download size={10} />
                    </button>
                    <button
                      type="button"
                      className="hud-btn"
                      style={{ padding: "3px 7px", fontSize: 10, borderRadius: 999 }}
                      onClick={() => {
                        navigator.clipboard?.writeText(p.code);
                        setCopiedId(idx);
                        setTimeout(() => setCopiedId(-1), 1500);
                      }}
                    >
                      {copiedId === idx ? <Check size={10} /> : <Copy size={10} />}
                    </button>
                  </div>
                </div>
                <div className="mono" style={{ fontSize: 10, color: "#94a3b8", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {p.preview}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Fullscreen Interactive Preview Sandbox */}
      {previewHtml && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 9999,
            background: "rgba(2, 6, 16, 0.96)",
            display: "flex",
            flexDirection: "column",
            padding: 10,
            gap: 8,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 12, color: "var(--cyan)", fontWeight: 800 }}>
              ▶ A.E.G.I.S. STÜDYO CANLI ÖNİZLEME
            </span>
            <button type="button" className="hud-btn danger" onClick={() => setPreviewHtml("")}>
              <X size={14} /> Kapat
            </button>
          </div>
          <iframe
            title="AEGIS Studio Preview"
            sandbox="allow-scripts"
            srcDoc={previewHtml}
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
