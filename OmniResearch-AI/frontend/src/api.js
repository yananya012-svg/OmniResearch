export const API = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
export async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(API + path, {
      ...options,
      headers: {...(!(options.body instanceof FormData) && options.body ? {"Content-Type":"application/json"} : {}), ...options.headers},
    });
  } catch { throw new Error("Backend is unreachable. Start FastAPI on port 8000 and check CORS."); }
  if (!response.ok) {
    let payload;
    try { payload = await response.json(); } catch { /* non-JSON response */ }
    const detail = payload?.detail;
    throw new Error(typeof detail==="string" ? detail : Array.isArray(detail) ? detail.map(d=>d.msg).join("; ") : "Request failed ("+response.status+")");
  }
  return response.json();
}
