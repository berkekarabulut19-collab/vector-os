// language: JavaScript, file: frontend/src/components/InAppBrowser.jsx, target: React 18
// Built-in J.A.R.V.I.S. OS In-App Browser with Smart Search, Direct/Proxy Frame-Bypass Mode & Quick Bookmarks
import React, { useEffect, useState } from "react";
import { Globe, ArrowLeft, ArrowRight, RotateCw, ExternalLink, Shield, X, Search } from "lucide-react";
import { getApiUrl, getStoredToken } from "../api.js";

const BOOKMARKS = [
  { label: "DuckDuckGo", url: "https://duckduckgo.com", proxy: true },
  { label: "Wikipedia TR", url: "https://tr.wikipedia.org", proxy: false },
  { label: "YouTube", url: "https://www.youtube.com/embed?listType=search&list=lofi+hip+hop", proxy: false },
  { label: "GitHub", url: "https://github.com/trending", proxy: true },
  { label: "Google", url: "https://www.google.com/search?igu=1", proxy: false },
  { label: "Haberler", url: "https://www.bbc.com/turkce", proxy: true },
];

function normalizeInputUrl(raw) {
  const s = String(raw || "").trim();
  if (!s) return "https://duckduckgo.com";
  if (/^https?:\/\//i.test(s)) return s;
  if (s.includes(".") && !s.includes(" ")) return `https://${s}`;
  return `https://duckduckgo.com/?q=${encodeURIComponent(s)}`;
}

function toEmbedIfYoutube(url) {
  const m = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/);
  if (m) return `https://www.youtube.com/embed/${m[1]}?autoplay=1`;
  return url;
}

export default function InAppBrowser({ initialUrl = "https://tr.wikipedia.org", onClose }) {
  const [history, setHistory] = useState([initialUrl || "https://tr.wikipedia.org"]);
  const [histIdx, setHistIdx] = useState(0);
  const [addr, setAddr] = useState(initialUrl || "https://tr.wikipedia.org");
  const [useProxy, setUseProxy] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!initialUrl) return;
    const norm = normalizeInputUrl(initialUrl);
    setAddr(norm);
    setHistory((prev) => {
      if (prev[prev.length - 1] === norm) return prev;
      const next = [...prev.slice(0, histIdx + 1), norm];
      setHistIdx(next.length - 1);
      return next;
    });
    // Auto-enable proxy for sites known to block direct iframes
    const blockedHosts = ["github.com", "duckduckgo.com", "reddit.com", "x.com", "twitter.com", "bbc.com"];
    setUseProxy(blockedHosts.some((h) => norm.toLowerCase().includes(h)));
  }, [initialUrl]);

  const currentUrl = history[histIdx] || "https://tr.wikipedia.org";
  const resolvedDirect = toEmbedIfYoutube(currentUrl);
  const iframeSrc = useProxy
    ? `${getApiUrl("/api/browser/proxy")}?url=${encodeURIComponent(currentUrl)}&token=${encodeURIComponent(getStoredToken())}`
    : resolvedDirect;

  const navigate = (rawUrl, forceProxy = null) => {
    const norm = normalizeInputUrl(rawUrl);
    const nextHist = [...history.slice(0, histIdx + 1), norm];
    setHistory(nextHist);
    setHistIdx(nextHist.length - 1);
    setAddr(norm);
    if (forceProxy !== null) {
      setUseProxy(forceProxy);
    } else {
      const blockedHosts = ["github.com", "duckduckgo.com", "reddit.com", "x.com", "bbc.com"];
      setUseProxy(blockedHosts.some((h) => norm.toLowerCase().includes(h)));
    }
  };

  const goBack = () => {
    if (histIdx <= 0) return;
    const ni = histIdx - 1;
    setHistIdx(ni);
    setAddr(history[ni]);
  };

  const goForward = () => {
    if (histIdx >= history.length - 1) return;
    const ni = histIdx + 1;
    setHistIdx(ni);
    setAddr(history[ni]);
  };

  return (
    <div
      className="hud-panel"
      style={{
        width: "100%",
        height: "100%",
        minHeight: 0,
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        padding: 8,
        gap: 7,
      }}
    >
      {/* Top Browser Toolbar */}
      <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0, flexWrap: "wrap" }}>
        <div style={{ display: "flex", gap: 4 }}>
          <button className="hud-btn" style={{ padding: "6px 8px" }} onClick={goBack} disabled={histIdx <= 0} title="Geri">
            <ArrowLeft size={13} />
          </button>
          <button className="hud-btn" style={{ padding: "6px 8px" }} onClick={goForward} disabled={histIdx >= history.length - 1} title="İleri">
            <ArrowRight size={13} />
          </button>
          <button className="hud-btn" style={{ padding: "6px 8px" }} onClick={() => setReloadKey((k) => k + 1)} title="Yenile">
            <RotateCw size={13} />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            navigate(addr);
          }}
          style={{ flex: 1, minWidth: 180, display: "flex", gap: 5 }}
        >
          <div style={{ position: "relative", flex: 1, minWidth: 0 }}>
            <Search size={13} color="var(--text-dim)" style={{ position: "absolute", left: 9, top: 10 }} />
            <input
              className="hud-input mono"
              style={{ paddingLeft: 28, paddingTop: 6, paddingBottom: 6, fontSize: 12 }}
              value={addr}
              onChange={(e) => setAddr(e.target.value)}
              placeholder="URL yaz veya webde ara..."
            />
          </div>
          <button type="submit" className="hud-btn active" style={{ padding: "6px 10px", whiteSpace: "nowrap" }}>
            <Globe size={13} /> Git
          </button>
        </form>

        <button
          className={`hud-btn ${useProxy ? "emerald" : ""}`}
          style={{ padding: "6px 9px", fontSize: 11, whiteSpace: "nowrap" }}
          onClick={() => setUseProxy((v) => !v)}
          title="Iframe engelleyen siteler için Proxy Engel Aşıcı mod"
        >
          <Shield size={12} /> {useProxy ? "Proxy: AÇIK" : "Direkt"}
        </button>

        <a
          href={currentUrl}
          target="_blank"
          rel="noreferrer"
          className="hud-btn"
          style={{ padding: "6px 8px", textDecoration: "none" }}
          title="Harici Tarayıcıda Aç"
        >
          <ExternalLink size={13} />
        </a>

        {onClose && (
          <button className="hud-btn danger" style={{ padding: "6px 8px" }} onClick={onClose} title="Tarayıcıyı Kapat">
            <X size={13} />
          </button>
        )}
      </div>

      {/* Quick Bookmarks Strip */}
      <div style={{ display: "flex", gap: 5, overflowX: "auto", flexShrink: 0, scrollbarWidth: "none" }}>
        {BOOKMARKS.map((bm) => (
          <button
            key={bm.label}
            className="hud-btn"
            style={{ padding: "3px 9px", fontSize: 10.5, whiteSpace: "nowrap", flexShrink: 0 }}
            onClick={() => navigate(bm.url, bm.proxy)}
          >
            {bm.label}
          </button>
        ))}
      </div>

      {/* Live Web Viewport */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          borderRadius: 4,
          overflow: "hidden",
          border: "1px solid var(--border-hud)",
          background: "#0a0f14",
        }}
      >
        <iframe
          key={`${iframeSrc}-${reloadKey}`}
          src={iframeSrc}
          title="J.A.R.V.I.S. In-App Browser"
          style={{ width: "100%", height: "100%", border: "none", background: "#ffffff" }}
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-presentation"
          allow="autoplay; fullscreen; clipboard-read; clipboard-write"
        />
      </div>
    </div>
  );
}
