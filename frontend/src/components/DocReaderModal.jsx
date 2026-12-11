// language: JavaScript, file: frontend/src/components/DocReaderModal.jsx, target: React 18 + Android WebView
// 100% Zero-API-Key PDF / TXT / MD / CSV Document Reader, Summarizer, Quiz Generator & Studio Voice Reader
import React, { useState } from "react";
import { X, Upload, FileText, Volume2, Sparkles, Send } from "lucide-react";
import { sendStandaloneMobileAI, speakBrowserLocal } from "../api.js";

async function extractTextFromFile(file) {
  const name = String(file?.name || "").toLowerCase();
  if (!name.endsWith(".pdf")) {
    return await file.text();
  }
  // PDF extraction via pdf.js ESM CDN (zero bundle bloat, works on mobile WebView!)
  try {
    const pdfjs = await import(/* @vite-ignore */ "https://esm.run/pdfjs-dist@4.8.69/build/pdf.min.mjs");
    if (pdfjs.GlobalWorkerOptions) {
      pdfjs.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.8.69/build/pdf.worker.min.mjs";
    }
    const buf = await file.arrayBuffer();
    const doc = await pdfjs.getDocument({ data: buf }).promise;
    const maxPages = Math.min(doc.numPages, 25);
    const parts = [];
    for (let p = 1; p <= maxPages; p++) {
      const page = await doc.getPage(p);
      const tc = await page.getTextContent();
      parts.push(tc.items.map((it) => it.str || "").join(" "));
    }
    const joined = parts.join("\n").replace(/\s+/g, " ").trim();
    if (joined.length >= 20) return joined;
  } catch {}
  // Lightweight offline fallback for uncompressed text streams in PDF
  try {
    const raw = await file.text();
    const matches = raw.match(/\(([^()]{3,200})\)/g) || [];
    const fallback = matches.map((s) => s.slice(1, -1)).join(" ").replace(/\s+/g, " ").trim();
    if (fallback.length >= 20) return fallback;
  } catch {}
  return "";
}

export default function DocReaderModal({ open, chip = "jarvis", onClose }) {
  const accent = chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";
  const chipLabel = chip === "ultron" ? "V.O.I.D." : chip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.";
  const [fileName, setFileName] = useState("");
  const [docText, setDocText] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);

  if (!open) return null;

  const handleFile = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setFileName(f.name);
    setBusy(true);
    setAnswer("Belge okunuyor...");
    const txt = await extractTextFromFile(f);
    setBusy(false);
    if (!txt) {
      setDocText("");
      setAnswer("Bu PDF tarama/resim formatında olabilir — metni kopyalayıp alttaki kutuya yapıştırabilir veya Kamera Vizörüyle okutabilirsin.");
      return;
    }
    setDocText(txt.slice(0, 14000));
    setAnswer(`✅ "${f.name}" okundu (${txt.length} karakter). Aşağıdan tek tıkla özetle, sınav sorusu çıkar veya soru sor!`);
  };

  const runDocPrompt = async (promptText) => {
    if (!docText.trim() || busy) return;
    setBusy(true);
    setAnswer("Belge analiz ediliyor...");
    const fullPrompt = `Aşağıdaki belgeye dayanarak net ve akıcı Türkçe cevap ver.\n\n[BELGE (${fileName || "Metin"}):]\n${docText.slice(0, 6500)}\n\n[İSTEK:] ${promptText}`;
    const res = await sendStandaloneMobileAI(fullPrompt, [], chip);
    setBusy(false);
    const rep = res?.reply || "Yanıt alınamadı.";
    setAnswer(rep);
  };

  return (
    <div
      onClick={(e) => { if (e.target === e.currentTarget) onClose?.(); }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 96,
        background: "rgba(2, 6, 12, 0.9)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 10,
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 520,
          maxHeight: "90dvh",
          display: "flex",
          flexDirection: "column",
          borderRadius: 22,
          background: "linear-gradient(180deg, rgba(4, 15, 24, 0.98), rgba(2, 7, 13, 0.99))",
          border: `1.5px solid ${accent}66`,
          overflow: "hidden",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "11px 14px", borderBottom: `1px solid ${accent}44` }}>
          <span className="mono" style={{ fontSize: 12, fontWeight: 800, color: accent, letterSpacing: "0.14em" }}>
            📄 {chipLabel} // PDF &amp; BELGE ANALİZİ
          </span>
          <button type="button" className="hud-btn" style={{ padding: "5px 8px", borderRadius: 999 }} onClick={onClose}>
            <X size={14} />
          </button>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
          <label
            className="hud-btn active"
            style={{ padding: "11px 14px", borderRadius: 14, justifyContent: "center", cursor: "pointer", fontSize: 12 }}
          >
            <Upload size={15} /> {fileName ? `Değiştir (${fileName})` : "PDF / TXT / MD / CSV Belge Seç"}
            <input type="file" accept=".pdf,.txt,.md,.csv,.json,text/plain,application/pdf" onChange={handleFile} style={{ display: "none" }} />
          </label>

          <textarea
            className="hud-input"
            rows={4}
            placeholder="Veya ders notu / makale metnini buraya yapıştır..."
            value={docText}
            onChange={(e) => setDocText(e.target.value)}
          />

          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 7 }}>
            <button type="button" className="hud-btn active" disabled={busy || !docText.trim()} onClick={() => runDocPrompt("Bu belgeyi 5 net, akıcı madde halinde özetle.")}>
              <Sparkles size={12} /> 5 Madde Özet
            </button>
            <button type="button" className="hud-btn emerald" disabled={busy || !docText.trim()} onClick={() => runDocPrompt("Bu belgeden çıkabilecek en zor 5 sınav/mülakat sorusunu ve kısa cevaplarını hazırla.")}>
              🎓 5 Sınav Sorusu
            </button>
            <button type="button" className="hud-btn" disabled={busy || !docText.trim()} onClick={() => runDocPrompt("Bu belgedeki en kritik tarihleri, sayıları ve aksiyon maddelerini çıkar.")}>
              <FileText size={12} /> Kritik Noktalar
            </button>
            <button type="button" className="hud-btn" disabled={!answer && !docText.trim()} onClick={() => speakBrowserLocal(answer || docText.slice(0, 700), null, null, chip)}>
              <Volume2 size={12} /> Sesli Oku
            </button>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!question.trim()) return;
              runDocPrompt(question.trim());
              setQuestion("");
            }}
            style={{ display: "flex", gap: 6 }}
          >
            <input className="hud-input" style={{ flex: 1 }} placeholder="Belge hakkında istediğini sor..." value={question} onChange={(e) => setQuestion(e.target.value)} />
            <button type="submit" className="hud-btn active" disabled={busy || !docText.trim()}><Send size={13} /></button>
          </form>

          {answer && (
            <div className="hud-panel" style={{ padding: 12, fontSize: 12.5, color: "#f1f5f9", whiteSpace: "pre-wrap", lineHeight: 1.55 }}>
              {answer}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
