// language: JavaScript, file: frontend/src/components/ChipDockModal.jsx, target: React 18
// Age of Ultron Physical Tape-Labeled Stark Neural Chip Selector & Horizontal Insertion Slot
import React, { useEffect, useState } from "react";
import { X, Check, Edit3, Play, Sparkles } from "lucide-react";
import {
  getAmbientVolume,
  getSfxVolume,
  isAmbientEnabled,
  playBoot,
  playChipInsert,
  playChipOpen,
  playHover,
  setAmbientEnabled,
  setAmbientVolume,
  setSfxVolume,
  startAmbient,
  stopAmbient,
} from "../soundFx.js";

const CHIP_CARDS = [
  {
    id: "jarvis",
    defaultName: "VECTOR",
    voiceLabel: "Orus · V.E.C.T.O.R. Nöral Ses",
    accent: "#00d8ff",
    glow: "rgba(0, 216, 255, 0.36)",
    glassBg: "linear-gradient(155deg, rgba(16, 84, 114, 0.85), rgba(4, 24, 38, 0.96))",
    tapeRotate: "-1.5deg",
  },
  {
    id: "friday",
    defaultName: "NOVA",
    voiceLabel: "Aoede · V.E.C.T.O.R. Nöral Ses",
    accent: "#ff9b1a",
    glow: "rgba(255, 155, 26, 0.36)",
    glassBg: "linear-gradient(155deg, rgba(132, 74, 10, 0.85), rgba(38, 18, 2, 0.96))",
    tapeRotate: "1.2deg",
  },
  {
    id: "ultron",
    defaultName: "VOID",
    voiceLabel: "Algenib · Sinema Void DSP",
    accent: "#ff243c",
    glow: "rgba(255, 36, 60, 0.42)",
    glassBg: "linear-gradient(155deg, rgba(132, 10, 24, 0.88), rgba(36, 3, 8, 0.98))",
    tapeRotate: "-1.8deg",
  },
];

export default function ChipDockModal({
  open,
  activeChip = "jarvis",
  customNames = {},
  autoInsertChip = null,
  onSelectChip,
  onRenameChip,
  onClose,
}) {
  const [inserting, setInserting] = useState(null);
  const [hoveredId, setHoveredId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editVal, setEditVal] = useState("");
  const [ambOn, setAmbOn] = useState(isAmbientEnabled);
  const [ambVol, setAmbVol] = useState(() => Math.round(getAmbientVolume() * 100));
  const [sfxVol, setSfxVol] = useState(() => Math.round(getSfxVolume() * 100));

  useEffect(() => {
    if (open) playChipOpen();
  }, [open]);

  useEffect(() => {
    if (!open || !autoInsertChip) return;
    setInserting(autoInsertChip);
    playChipInsert(autoInsertChip);
    const t = setTimeout(() => {
      setInserting(null);
      onClose?.();
    }, 950);
    return () => clearTimeout(t);
  }, [open, autoInsertChip]);

  if (!open) return null;

  const handleCardSelect = async (chipId) => {
    if (inserting) return;
    setInserting(chipId);
    playChipInsert(chipId);
    try {
      await onSelectChip?.(chipId);
    } catch {}
    setTimeout(() => {
      setInserting(null);
      onClose?.();
    }, 750);
  };

  const startRename = (e, card) => {
    e.stopPropagation();
    setEditingId(card.id);
    setEditVal(customNames[card.id] || card.defaultName);
  };

  const commitRename = (e, chipId) => {
    e.stopPropagation();
    const cleaned = editVal.trim().toUpperCase().slice(0, 14);
    if (cleaned) onRenameChip?.(chipId, cleaned);
    setEditingId(null);
  };

  const dockedChip = inserting || activeChip;
  const dockedMeta = CHIP_CARDS.find((c) => c.id === dockedChip) || CHIP_CARDS[0];

  return (
    <div
      onClick={() => !inserting && onClose?.()}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 95,
        background: "rgba(3, 5, 8, 0.96)",
        backdropFilter: "blur(16px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 24,
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "100%",
          maxWidth: 860,
          display: "flex",
          flexDirection: "column",
          gap: 28,
        }}
      >
        {/* Minimal Cinematic Header */}
        <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
          <div>
            <div className="mono" style={{ fontSize: 22, fontWeight: 800, letterSpacing: "0.34em", color: "#f8fafc" }}>
              AI MODELLERİ
            </div>
            <div style={{ fontSize: 13, color: "#94a3b8", marginTop: 6 }}>
              Takmak istediğin çipi seç.
            </div>
          </div>
          {!inserting && (
            <button
              className="hud-btn"
              onClick={onClose}
              style={{
                width: 40,
                height: 40,
                padding: 0,
                justifyContent: "center",
                borderRadius: 10,
                borderColor: "rgba(255,255,255,0.16)",
              }}
            >
              <X size={16} />
            </button>
          )}
        </div>

        {/* 3 Physical Tape-Labeled Stark Neural Cards Seated Above/Inside Horizontal Dock Slot */}
        <div style={{ position: "relative", paddingTop: 12, paddingBottom: 18 }}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(3, minmax(180px, 232px))",
              justifyContent: "center",
              gap: 32,
              alignItems: "end",
              position: "relative",
              zIndex: 2,
            }}
          >
            {CHIP_CARDS.map((card) => {
              const isDocked = dockedChip === card.id;
              const isHovered = hoveredId === card.id;
              const displayName = (customNames[card.id] || card.defaultName).replace(/\./g, "");

              return (
                <div
                  key={card.id}
                  style={{ display: "flex", flexDirection: "column", alignItems: "center" }}
                >
                  <div
                    onMouseEnter={() => {
                      if (!inserting) {
                        setHoveredId(card.id);
                        playHover();
                      }
                    }}
                    onMouseLeave={() => setHoveredId(null)}
                    onClick={() => handleCardSelect(card.id)}
                    style={{
                      width: "100%",
                      height: 300,
                      borderRadius: 14,
                      background: "linear-gradient(180deg, #2b303a 0%, #171a21 48%, #101218 100%)",
                      border: `1.5px solid ${isDocked || isHovered ? card.accent : "rgba(255,255,255,0.14)"}`,
                      boxShadow: isDocked
                        ? `0 0 42px ${card.glow}, inset 0 1px 0 rgba(255,255,255,0.18)`
                        : isHovered
                        ? `0 18px 34px rgba(0,0,0,0.65), 0 0 26px ${card.glow}`
                        : "0 16px 32px rgba(0,0,0,0.55)",
                      position: "relative",
                      cursor: inserting ? "default" : "pointer",
                      transform: isDocked
                        ? "translateY(26px)"
                        : isHovered
                        ? "translateY(-10px)"
                        : "translateY(0px)",
                      transition: "transform 0.42s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.3s ease, border-color 0.25s ease",
                      padding: "16px 18px 14px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                    }}
                  >
                    {/* 2 Corner Screws */}
                    <span style={{ position: "absolute", top: 8, left: 10, width: 5, height: 5, borderRadius: "50%", background: "#475569" }} />
                    <span style={{ position: "absolute", top: 8, right: 10, width: 5, height: 5, borderRadius: "50%", background: "#475569" }} />

                    {/* Left & Right Glowing Side Rails */}
                    <span
                      style={{
                        position: "absolute",
                        left: 5,
                        top: 26,
                        bottom: 42,
                        width: 5,
                        borderRadius: 3,
                        background: card.accent,
                        boxShadow: `0 0 14px ${card.accent}`,
                        opacity: isDocked || isHovered ? 0.95 : 0.65,
                      }}
                    />
                    <span
                      style={{
                        position: "absolute",
                        right: 5,
                        top: 26,
                        bottom: 42,
                        width: 5,
                        borderRadius: 3,
                        background: card.accent,
                        boxShadow: `0 0 14px ${card.accent}`,
                        opacity: isDocked || isHovered ? 0.95 : 0.65,
                      }}
                    />

                    {/* Handwritten Masking-Tape Label (Exact Iron Man / Age of Ultron Stark Chip Aesthetic!) */}
                    <div
                      style={{
                        background: "linear-gradient(180deg, #ede9dc 0%, #dcd6c6 100%)",
                        borderRadius: 4,
                        padding: "12px 10px",
                        boxShadow: "0 4px 10px rgba(0,0,0,0.45)",
                        transform: `rotate(${card.tapeRotate})`,
                        textAlign: "center",
                        position: "relative",
                      }}
                    >
                      {editingId === card.id ? (
                        <div onClick={(e) => e.stopPropagation()} style={{ display: "flex", gap: 4, justifyContent: "center" }}>
                          <input
                            value={editVal}
                            onChange={(e) => setEditVal(e.target.value)}
                            onKeyDown={(e) => e.key === "Enter" && commitRename(e, card.id)}
                            style={{
                              width: 118,
                              border: "1px solid #334155",
                              borderRadius: 3,
                              padding: "2px 6px",
                              fontSize: 15,
                              fontWeight: 800,
                              textAlign: "center",
                              background: "#fff",
                              color: "#0f172a",
                            }}
                            autoFocus
                          />
                          <button
                            type="button"
                            onClick={(e) => commitRename(e, card.id)}
                            style={{ background: "#0f172a", color: "#fff", border: "none", borderRadius: 3, padding: "2px 6px", cursor: "pointer" }}
                          >
                            <Check size={12} />
                          </button>
                        </div>
                      ) : (
                        <div
                          style={{
                            fontFamily: "'Segoe Print', 'Comic Sans MS', 'Bradley Hand', cursive",
                            fontSize: 22,
                            fontWeight: 700,
                            letterSpacing: "0.08em",
                            color: "#0f172a",
                            lineHeight: 1.1,
                          }}
                        >
                          {displayName}
                        </div>
                      )}

                      {/* Tiny Edit & Audio Preview Icons */}
                      <div style={{ position: "absolute", top: 3, right: 4, display: "flex", gap: 3 }}>
                        <button
                          type="button"
                          onClick={(e) => { e.stopPropagation(); playBoot(card.id); }}
                          title="Çip ses efektini dinle"
                          style={{ background: "transparent", border: "none", color: "#475569", cursor: "pointer", padding: 1 }}
                        >
                          <Play size={10} />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => startRename(e, card)}
                          title="Etiketi düzenle"
                          style={{ background: "transparent", border: "none", color: "#475569", cursor: "pointer", padding: 1 }}
                        >
                          <Edit3 size={10} />
                        </button>
                      </div>
                    </div>

                    {/* Translucent Glowing Circuit Board Window */}
                    <div
                      style={{
                        flex: 1,
                        margin: "12px 2px",
                        borderRadius: 6,
                        background: card.glassBg,
                        border: `1px solid ${card.accent}66`,
                        boxShadow: `inset 0 0 24px ${card.glow}`,
                        position: "relative",
                        overflow: "hidden",
                      }}
                    >
                      <svg viewBox="0 0 180 140" style={{ width: "100%", height: "100%", display: "block" }}>
                        <g stroke="#ffffff" strokeWidth="1.5" fill="none" opacity="0.72">
                          <path d="M18 140 V92 L46 64 H102 L126 40 V12" />
                          <path d="M54 140 V106 L86 74 H142 L166 50" />
                          <path d="M128 140 V88 L152 64 V18" />
                          <path d="M10 38 H56 L78 16 H112" />
                          <path d="M98 140 V112 L74 88 H34" />
                        </g>
                        <g fill="#ffffff" opacity="0.9">
                          <circle cx="46" cy="64" r="2.6" />
                          <circle cx="102" cy="64" r="2.6" />
                          <circle cx="126" cy="40" r="2.8" />
                          <circle cx="86" cy="74" r="2.4" />
                          <circle cx="152" cy="64" r="2.6" />
                          <circle cx="56" cy="38" r="2.4" />
                        </g>
                      </svg>
                      <div
                        className="mono"
                        style={{
                          position: "absolute",
                          bottom: 5,
                          left: 0,
                          right: 0,
                          textAlign: "center",
                          fontSize: 9,
                          color: "rgba(255,255,255,0.8)",
                          letterSpacing: "0.08em",
                        }}
                      >
                        {card.voiceLabel}
                      </div>
                    </div>

                    {/* 8 Thick Gold Contact Pins */}
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(8, 1fr)", gap: 5, height: 24, padding: "0 4px" }}>
                      {Array.from({ length: 8 }).map((_, idx) => (
                        <div
                          key={idx}
                          style={{
                            borderRadius: 2,
                            background: "linear-gradient(180deg, #f3d27a 0%, #c89a38 55%, #8f681d 100%)",
                            boxShadow: "inset 0 1px 1px rgba(255,255,255,0.45)",
                          }}
                        />
                      ))}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Horizontal Dark Metallic Insertion Slot Bar */}
          <div
            style={{
              marginTop: 4,
              height: 18,
              borderRadius: 6,
              background: "linear-gradient(180deg, #05070a 0%, #171b24 52%, #090c11 100%)",
              border: "1px solid rgba(255,255,255,0.08)",
              boxShadow: `0 6px 26px rgba(0,0,0,0.85), 0 0 24px ${dockedMeta.glow}`,
              position: "relative",
              zIndex: 3,
            }}
          />

          {/* "T A K I L I" Indicator Directly Under Active Docked Card */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(3, minmax(180px, 232px))",
              justifyContent: "center",
              gap: 32,
              marginTop: 10,
            }}
          >
            {CHIP_CARDS.map((card) => (
              <div
                key={card.id}
                className="mono"
                style={{
                  textAlign: "center",
                  fontSize: 11,
                  fontWeight: 700,
                  letterSpacing: "0.38em",
                  color: dockedChip === card.id ? card.accent : "transparent",
                  textShadow: dockedChip === card.id ? `0 0 12px ${card.glow}` : "none",
                }}
              >
                TAKILI
              </div>
            ))}
          </div>
        </div>

        {/* Clean Compact Atmosphere & SFX Bar */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "auto minmax(0, 1fr) minmax(0, 1fr)",
            alignItems: "center",
            gap: 16,
            padding: "10px 14px",
            borderRadius: 8,
            background: "rgba(255,255,255,0.03)",
            border: "1px solid rgba(255,255,255,0.08)",
          }}
        >
          <button
            type="button"
            className={`hud-btn ${ambOn ? "active" : ""}`}
            onClick={() => {
              const next = !ambOn;
              setAmbOn(next);
              setAmbientEnabled(next);
              if (next) startAmbient(activeChip);
              else stopAmbient();
            }}
          >
            <Sparkles size={13} /> Ambiyans: {ambOn ? "AÇIK" : "KAPALI"}
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="mono" style={{ fontSize: 10.5, color: "#94a3b8", whiteSpace: "nowrap" }}>
              AMBİYANS {ambVol}%
            </span>
            <input
              type="range"
              min={0}
              max={100}
              value={ambVol}
              onChange={(e) => {
                const v = Number(e.target.value);
                setAmbVol(v);
                setAmbientVolume(v / 100);
              }}
              style={{ width: "100%", accentColor: dockedMeta.accent }}
            />
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="mono" style={{ fontSize: 10.5, color: "#94a3b8", whiteSpace: "nowrap" }}>
              EFEKT SFX {sfxVol}%
            </span>
            <input
              type="range"
              min={0}
              max={100}
              value={sfxVol}
              onChange={(e) => {
                const v = Number(e.target.value);
                setSfxVol(v);
                setSfxVolume(v / 100);
              }}
              onMouseUp={() => playHover()}
              style={{ width: "100%", accentColor: dockedMeta.accent }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
