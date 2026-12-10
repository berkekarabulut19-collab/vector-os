// language: JavaScript, file: frontend/src/main.jsx, target: React 18
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./index.css";

if (typeof window !== "undefined") {
  if (window.__vectorBootTimer) clearTimeout(window.__vectorBootTimer);
  // Silent global guard so background network aborts never crash Android WebView
  window.addEventListener("unhandledrejection", (ev) => {
    try { ev.preventDefault(); } catch {}
  });
}

class RootErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errMsg: "" };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, errMsg: String(error?.message || error || "Bilinmeyen arayüz hatası") };
  }
  componentDidCatch(error) {
    try { console.error("[VECTOR-OS Crash Guard]", error); } catch {}
  }
  handleRepair = () => {
    try {
      localStorage.removeItem("vector_chat_history_v1");
      sessionStorage.clear();
    } catch {}
    window.location.replace(window.location.pathname + "?mode=mobile&repaired=" + Date.now());
  };
  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            minHeight: "100dvh",
            background: "radial-gradient(circle at 50% 35%, rgba(239,68,68,0.16), #030712 72%)",
            color: "#f8fafc",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: 24,
            textAlign: "center",
            gap: 14,
            fontFamily: "system-ui, sans-serif",
          }}
        >
          <div style={{ fontSize: 13, fontWeight: 800, letterSpacing: "0.22em", color: "#38bdf8" }}>
            V.E.C.T.O.R. OS · KORUMA MODU
          </div>
          <div style={{ fontSize: 12, color: "#cbd5e1", maxWidth: 340, lineHeight: 1.5 }}>
            Arayüz beklenmedik bir hata yakaladı ({this.state.errMsg.slice(0, 120)}). Tek dokunuşla temiz başlatabilirsin.
          </div>
          <button
            onClick={this.handleRepair}
            style={{
              padding: "11px 20px",
              borderRadius: 999,
              border: "1px solid rgba(56,189,248,0.55)",
              background: "rgba(6,182,212,0.18)",
              color: "#67e8f9",
              fontWeight: 700,
              fontSize: 12,
              cursor: "pointer",
            }}
          >
            OTOMATİK ONAR &amp; YENİDEN BAŞLAT
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <RootErrorBoundary>
      <App />
    </RootErrorBoundary>
  </React.StrictMode>
);
