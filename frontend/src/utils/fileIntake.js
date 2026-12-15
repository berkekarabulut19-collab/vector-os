// language: JavaScript, file: frontend/src/utils/fileIntake.js, target: React 18
import { apiFetch, getApiUrl, getStoredToken } from "../api.js";

export const UNIVERSAL_FILE_ACCEPT =
  "image/*,.pdf,.zip,.glb,.gltf,.obj,.stl,.blend,.py,.js,.jsx,.ts,.tsx,.mjs,.cjs,.cpp,.c,.h,.hpp,.cs,.gd,.lua,.luau,.rs,.go,.java,.glsl,.wgsl,.shader,.html,.css,.scss,.json,.yaml,.yml,.toml,.xml,.sql,.md,.txt,.csv,.sh,.ps1,.bat";

const IMAGE_EXTS = new Set(["png", "jpg", "jpeg", "webp", "gif", "bmp", "svg"]);
const BINARY_3D_EXTS = new Set(["glb", "gltf", "obj", "stl", "blend", "fbx", "zip", "pdf"]);

export function formatBytes(bytes = 0) {
  const b = Number(bytes) || 0;
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / (1024 * 1024)).toFixed(2)} MB`;
}

export async function readFilesForIntake(fileList, maxCharsPerFile = 32000) {
  const files = Array.from(fileList || []).slice(0, 12);
  const items = [];
  for (const file of files) {
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    const isImage = file.type?.startsWith("image/") || IMAGE_EXTS.has(ext);
    if (isImage) {
      const dataUrl = await new Promise((resolve) => {
        const r = new FileReader();
        r.onload = () => resolve(String(r.result || ""));
        r.onerror = () => resolve("");
        r.readAsDataURL(file);
      });
      items.push({
        id: `${file.name}_${file.size}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        name: file.name,
        ext,
        size: file.size,
        kind: "image",
        dataUrl,
        text: "",
        fileObj: file,
      });
    } else if (BINARY_3D_EXTS.has(ext)) {
      items.push({
        id: `${file.name}_${file.size}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        name: file.name,
        ext,
        size: file.size,
        kind: ext === "zip" ? "archive" : (ext === "pdf" ? "pdf" : "asset3d"),
        dataUrl: "",
        text: `[Eklenti: ${file.name} (${formatBytes(file.size)}, tür: .${ext}) — PC Workspace'e aktarılabilir]`,
        fileObj: file,
      });
    } else {
      const rawText = await new Promise((resolve) => {
        const r = new FileReader();
        r.onload = () => resolve(String(r.result || ""));
        r.onerror = () => resolve("");
        r.readAsText(file);
      });
      const truncated = rawText.length > maxCharsPerFile;
      items.push({
        id: `${file.name}_${file.size}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        name: file.name,
        ext,
        size: file.size,
        kind: "code",
        dataUrl: "",
        text: rawText.slice(0, maxCharsPerFile) + (truncated ? `\n... [kısaltıldı, toplam ${rawText.length} karakter]` : ""),
        fileObj: file,
      });
    }
  }
  return items;
}

export function buildPromptWithAttachments(userText, attachments = []) {
  const cleanUser = String(userText || "").trim();
  const codeAndMeta = attachments.filter((a) => a.kind !== "image" && a.text);
  if (!codeAndMeta.length) return cleanUser;
  const blocks = codeAndMeta.map(
    (a) => `\n--- DOSYA: ${a.name} (${formatBytes(a.size)}) ---\n${a.text}\n--- DOSYA SONU: ${a.name} ---`
  );
  const head = cleanUser || "Eklediğim dosyaları eksiksiz incele, hataları bul ve gereken geliştirmeyi yap.";
  return `${head}\n${blocks.join("\n")}`;
}

export async function uploadFileToWorkspace(fileObj, { subdir = "", extractZip = true } = {}) {
  const fd = new FormData();
  fd.append("file", fileObj);
  const qs = new URLSearchParams();
  if (subdir) qs.set("subdir", subdir);
  qs.set("extract_zip", extractZip ? "true" : "false");
  const tok = getStoredToken();
  const res = await fetch(getApiUrl(`/api/workspace/upload?${qs.toString()}`), {
    method: "POST",
    headers: tok ? { "X-Jarvis-Token": tok } : {},
    body: fd,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
  return data;
}

export async function auditWorkspaceFileApi(relPath) {
  return apiFetch("/api/workspace/audit-file", {
    method: "POST",
    body: JSON.stringify({ path: relPath }),
  });
}
