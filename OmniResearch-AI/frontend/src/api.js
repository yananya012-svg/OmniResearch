const configuredApi = import.meta.env.VITE_API_URL || "http://localhost:8000";
export const API = import.meta.env.DEV ? configuredApi.replace(/\/$/, "") : "";

export class ApiError extends Error {
  constructor(message, status = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let csrfToken = "";

function isStateChanging(method) {
  return !["GET", "HEAD", "OPTIONS"].includes(method);
}

export async function api(path, options = {}) {
  let response;
  const method = (options.method || "GET").toUpperCase();
  const headers = {
    ...(!(options.body instanceof FormData) && options.body ? {"Content-Type":"application/json"} : {}),
    ...options.headers,
  };
  if (csrfToken && isStateChanging(method) && path !== "/api/auth/login") {
    headers["X-CSRF-Token"] = csrfToken;
  }
  try {
    response = await fetch(API + path, {
      ...options,
      credentials: "include",
      headers,
    });
  } catch {
    throw new ApiError("Backend is temporarily unreachable. Please retry.");
  }
  if (!response.ok) {
    if (response.status === 401) csrfToken = "";
    let payload;
    try { payload = await response.json(); } catch { /* non-JSON response */ }
    const detail = payload?.detail;
    const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(d=>d.msg).join("; ") : "Request failed ("+response.status+")";
    throw new ApiError(message, response.status);
  }
  const result = await response.json();
  if (typeof result.csrf_token === "string") csrfToken = result.csrf_token;
  if (path === "/api/auth/logout") csrfToken = "";
  return result;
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
