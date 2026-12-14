// language: JavaScript, file: frontend/src/chatThreads.js, target: React 18 + Browser/Android
// Multi-Session Persistent Chat Threads Engine + IndexedDB Heavy Media Offload + 3-Layer Reset Stamp

const THREADS_KEY = "vector_apex_chat_threads_v1";
const ACTIVE_THREAD_KEY = "vector_apex_active_thread_v1";
const LEGACY_HISTORY_KEY = "vector_chat_history_v1";
const PINNED_MSGS_KEY = "vector_apex_pinned_msgs";
const RESET_TS_KEY = "vector_apex_chat_reset_ts";
const IDB_NAME = "vector_apex_media_v1";
const IDB_STORE = "images";

const memoryMediaCache = new Map();

function openMediaDb() {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("no_idb"));
      return;
    }
    const req = indexedDB.open(IDB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(IDB_STORE)) {
        db.createObjectStore(IDB_STORE);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error || new Error("idb_open_failed"));
  });
}

export async function saveMediaToIdb(key, dataUrl) {
  if (!key || !dataUrl) return;
  memoryMediaCache.set(key, dataUrl);
  try {
    const db = await openMediaDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      tx.objectStore(IDB_STORE).put(dataUrl, key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {}
}

export async function loadMediaFromIdb(key) {
  if (!key) return "";
  if (memoryMediaCache.has(key)) return memoryMediaCache.get(key) || "";
  try {
    const db = await openMediaDb();
    const val = await new Promise((resolve) => {
      const tx = db.transaction(IDB_STORE, "readonly");
      const req = tx.objectStore(IDB_STORE).get(key);
      req.onsuccess = () => resolve(typeof req.result === "string" ? req.result : "");
      req.onerror = () => resolve("");
    });
    db.close();
    if (val) memoryMediaCache.set(key, val);
    return val;
  } catch {
    return "";
  }
}

export async function clearMediaIdbCache() {
  memoryMediaCache.clear();
  try {
    const db = await openMediaDb();
    await new Promise((resolve) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      tx.objectStore(IDB_STORE).clear();
      tx.oncomplete = () => resolve();
      tx.onerror = () => resolve();
    });
    db.close();
  } catch {}
}

// Replaces heavy inline base64 data:image URLs inside messages with lightweight idb:<key> refs for localStorage
function offloadHeavyImagesSync(messages) {
  if (!Array.isArray(messages)) return [];
  return messages.slice(-120).map((m, idx) => {
    const raw = String(m?.text || "");
    if (!raw.includes("[[IMG:data:image/")) return m;
    let seq = 0;
    const replaced = raw.replace(/\[\[IMG:(data:image\/[^\]]+)\]\]/g, (_all, dataUrl) => {
      seq++;
      const key = `img_${m.ts || Date.now()}_${idx}_${seq}_${dataUrl.length}`;
      saveMediaToIdb(key, dataUrl);
      return `[[IMG:idb:${key}]]`;
    });
    return { ...m, text: replaced };
  });
}

export async function hydrateMessagesMedia(messages) {
  if (!Array.isArray(messages) || !messages.length) return messages || [];
  let changed = false;
  const out = await Promise.all(
    messages.map(async (m) => {
      const raw = String(m?.text || "");
      if (!raw.includes("[[IMG:idb:")) return m;
      const matches = [...raw.matchAll(/\[\[IMG:idb:([^\]]+)\]\]/g)];
      if (!matches.length) return m;
      let nextTxt = raw;
      for (const hit of matches) {
        const key = hit[1];
        const dataUrl = await loadMediaFromIdb(key);
        if (dataUrl) {
          nextTxt = nextTxt.replace(hit[0], `[[IMG:${dataUrl}]]`);
          changed = true;
        }
      }
      return { ...m, text: nextTxt };
    })
  );
  return changed ? out : messages;
}

export function getLastResetTs() {
  try {
    return Number(localStorage.getItem(RESET_TS_KEY) || 0) || 0;
  } catch {
    return 0;
  }
}

export function setLastResetTs(ts = Date.now()) {
  try {
    localStorage.setItem(RESET_TS_KEY, String(Number(ts) || Date.now()));
  } catch {}
}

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
    .replace(/\[\[IMG:[^\]]+\]\]/g, "")
    .replace(/^\s*\[[^\]]+\]\s*/g, "")
    .replace(/^\/[a-z0-9_-]+\s*/i, "")
    .replace(/^📎\s*/g, "")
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
      messages: offloadHeavyImagesSync(t.messages),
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
  const lightMsgs = offloadHeavyImagesSync(messages);
  const next = threads.map((t) => {
    if (t.id !== threadId) return t;
    found = true;
    const autoTitle = !t.customTitle && (!t.title || t.title === "Yeni Sohbet") ? deriveThreadTitle(messages) : t.title;
    return {
      ...t,
      title: autoTitle || "Yeni Sohbet",
      updatedAt: Date.now(),
      messages: lightMsgs,
    };
  });
  if (!found && threadId) {
    next.unshift({
      id: threadId,
      title: deriveThreadTitle(messages),
      pinned: false,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: lightMsgs,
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
    try {
      localStorage.removeItem(LEGACY_HISTORY_KEY);
    } catch {}
    return { threads: [fresh], activeId: fresh.id };
  }
  saveThreads(rest);
  setStoredActiveThreadId(rest[0].id);
  return { threads: rest, activeId: rest[0].id };
}

export function clearAllThreads(threads = [], { keepPinned = false } = {}) {
  const now = Date.now();
  const kept = keepPinned ? (Array.isArray(threads) ? threads.filter((t) => Boolean(t?.pinned)) : []) : [];
  const fresh = {
    id: makeThreadId(),
    title: "Yeni Sohbet",
    pinned: false,
    createdAt: now,
    updatedAt: now,
    messages: [],
  };
  const next = [fresh, ...kept];
  setLastResetTs(now);
  try {
    localStorage.removeItem(LEGACY_HISTORY_KEY);
    if (!keepPinned) {
      localStorage.removeItem(PINNED_MSGS_KEY);
      clearMediaIdbCache();
    }
    localStorage.setItem("aegis_sync_ts", String(now));
  } catch {}
  saveThreads(next);
  setStoredActiveThreadId(fresh.id);
  return { threads: next, activeId: fresh.id, resetTs: now, keptCount: kept.length };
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
