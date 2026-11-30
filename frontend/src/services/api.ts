export const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export const getHistory = async () => {
  const res = await fetch(`${API_URL}/api/history/conversations`);
  if (!res.ok) return [];
  return await res.json();
};
