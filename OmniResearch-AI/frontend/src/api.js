const configuredApi = import.meta.env.VITE_API_URL || "http://localhost:8000";
export const API = import.meta.env.DEV ? configuredApi.replace(/\/$/, "") : "";
export async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(API + path, {
      ...options,
      credentials: "include",
      headers: {...(!(options.body instanceof FormData) && options.body ? {"Content-Type":"application/json"} : {}), ...options.headers},
    });
  } catch { throw new Error("Backend is unreachable. Start FastAPI on port 8000 and check CORS."); }
  if (!response.ok) {
    let payload;
    try { payload = await response.json(); } catch { /* non-JSON response */ }
    const detail = payload?.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(d=>d.msg).join("; ") : "Request failed ("+response.status+")");
  }
  return response.json();
}

export async function downloadPdf(path, filename) {
  const response = await fetch(API + path, {credentials:"include"});
  if (!response.ok) throw new Error("Could not download the PDF.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
