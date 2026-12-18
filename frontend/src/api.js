import axios from "axios";
// Backend address. Change this if you deploy the backend somewhere else.
export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api" });
api.interceptors.request.use((c) => {
  const t = localStorage.getItem("token");
  if (t) c.headers.Authorization = `Bearer ${t}`;
  return c;
});
api.interceptors.response.use((r) => r, (e) => {
  if (e.response?.status === 401 && localStorage.getItem("token")) { localStorage.removeItem("token"); location.href = "/login"; }
  return Promise.reject(e);
});
export const errText = (e) => e.response?.data?.error || e.response?.data?.detail || "Something went wrong. Is the backend running?";
export const mcls = (m) => (m == null ? "na" : m < 0.5 ? "weak" : m < 0.75 ? "mid" : "good");
export const mlabel = (m) => (m == null ? "Not assessed" : m < 0.5 ? "Weak" : m < 0.75 ? "Needs revision" : "Strong");
export async function download(path, name) {
  const r = await api.get(path, { responseType: "blob" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(r.data); a.download = name; a.click(); URL.revokeObjectURL(a.href);
}
