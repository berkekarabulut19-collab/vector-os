// language: JavaScript, file: frontend/src/chatThreads.js, target: React 18 + Browser/Android
// Multi-Session Persistent Chat Threads Engine (ChatGPT / Gemini / Claude style)

const THREADS_KEY = "vector_apex_chat_threads_v1";
const ACTIVE_THREAD_KEY = "vector_apex_active_thread_v1";

function safeParse(raw, fallback) {
  try {
    const v = JSON.parse(raw);
    return v ?? fallback;
  } catch {
    return fallback;
  }
}

export function makeThreadId() {
  return `th_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

export function deriveThreadTitle(messages = []) {
  const firstUser = messages.find((m) => m?.role === "user" && String(m.text || "").trim());
  if (!firstUser) return "Yeni Sohbet";
  const cleaned = String(firstUser.text)
    .replace(/^\s*\[[^\]]+\]\s*/g, "")
    .replace(/^\/[a-z0-9_-]+\s*/i, "")
    .replace(/\s+/g, " ")
    .trim();
  if (!cleaned) return "Yeni Sohbet";
  return cleaned.length > 42 ? `${cleaned.slice(0, 42)}…` : cleaned;
}

export function loadThreads() {
  try {
    const arr = safeParse(localStorage.getItem(THREADS_KEY), []);
    if (Array.isArray(arr) && arr.length > 0) {
      return arr
        .filter((t) => t && t.id)
        .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || Number(b.updatedAt || 0) - Number(a.updatedAt || 0));
    }
  } catch {}
  const initial = {
    id: makeThreadId(),
    title: "Yeni Sohbet",
    pinned: false,
    createdAt: Date.now(),
    updatedAt: Date.now(),
    messages: [],
  };
  saveThreads([initial]);
  return [initial];
}

export function saveThreads(threads) {
  try {
    const trimmed = (Array.isArray(threads) ? threads : []).slice(0, 40).map((t) => ({
      ...t,
      messages: Array.isArray(t.messages) ? t.messages.slice(-120) : [],
    }));
    localStorage.setItem(THREADS_KEY, JSON.stringify(trimmed));
  } catch {}
}

export function getStoredActiveThreadId(threads) {
  try {
    const id = localStorage.getItem(ACTIVE_THREAD_KEY) || "";
    if (id && threads.some((t) => t.id === id)) return id;
  } catch {}
  return threads[0]?.id || "";
}

export function setStoredActiveThreadId(id) {
  try {
    if (id) localStorage.setItem(ACTIVE_THREAD_KEY, id);
  } catch {}
}

export function createNewThread(threads, title = "Yeni Sohbet") {
  const fresh = {
    id: makeThreadId(),
    title,
    pinned: false,
    createdAt: Date.now(),
    updatedAt: Date.now(),
    messages: [],
  };
  const next = [fresh, ...threads];
  saveThreads(next);
  setStoredActiveThreadId(fresh.id);
  return { threads: next, activeId: fresh.id, thread: fresh };
}

export function updateThreadMessages(threads, threadId, messages) {
  let found = false;
  const next = threads.map((t) => {
    if (t.id !== threadId) return t;
    found = true;
    const autoTitle = !t.customTitle && (!t.title || t.title === "Yeni Sohbet") ? deriveThreadTitle(messages) : t.title;
    return {
      ...t,
      title: autoTitle || "Yeni Sohbet",
      updatedAt: Date.now(),
      messages: Array.isArray(messages) ? messages.slice(-120) : [],
    };
  });
  if (!found && threadId) {
    next.unshift({
      id: threadId,
      title: deriveThreadTitle(messages),
      pinned: false,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: Array.isArray(messages) ? messages.slice(-120) : [],
    });
  }
  next.sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || Number(b.updatedAt || 0) - Number(a.updatedAt || 0));
  saveThreads(next);
  return next;
}

export function renameThreadById(threads, threadId, newTitle) {
  const clean = String(newTitle || "").trim().slice(0, 60);
  if (!clean) return threads;
  const next = threads.map((t) => (t.id === threadId ? { ...t, title: clean, customTitle: true, updatedAt: Date.now() } : t));
  saveThreads(next);
  return next;
}

export function togglePinThreadById(threads, threadId) {
  const next = threads
    .map((t) => (t.id === threadId ? { ...t, pinned: !t.pinned } : t))
    .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || Number(b.updatedAt || 0) - Number(a.updatedAt || 0));
  saveThreads(next);
  return next;
}

export function deleteThreadById(threads, threadId) {
  const rest = threads.filter((t) => t.id !== threadId);
  if (rest.length === 0) {
    const fresh = {
      id: makeThreadId(),
      title: "Yeni Sohbet",
      pinned: false,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: [],
    };
    saveThreads([fresh]);
    setStoredActiveThreadId(fresh.id);
    return { threads: [fresh], activeId: fresh.id };
  }
  saveThreads(rest);
  setStoredActiveThreadId(rest[0].id);
  return { threads: rest, activeId: rest[0].id };
}

export function exportThreadAsJson(thread) {
  if (!thread) return;
  const blob = new Blob([JSON.stringify(thread, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `vector_apex_${(thread.title || "sohbet").replace(/[^a-zA-Z0-9_-]+/g, "_").slice(0, 28)}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1200);
}
