// Lightweight fetch wrapper for Django REST Framework endpoints.
const api = (() => {
  const getBaseUrl = () =>
    (window.APPLYEASE_CONFIG && window.APPLYEASE_CONFIG.API_BASE_URL) ||
    "http://127.0.0.1:8000/api";

  const getToken = () => localStorage.getItem("applyease_token");
  const setToken = (token) => localStorage.setItem("applyease_token", token);
  const clearToken = () => localStorage.removeItem("applyease_token");

  async function request(path, options = {}) {
    const headers = {
      ...(options.headers || {}),
    };

    if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    const token = getToken();
    if (token) {
      headers["Authorization"] = `Token ${token}`;
    }

    const response = await fetch(`${getBaseUrl()}${path}`, {
      ...options,
      headers,
    });

    if (response.status === 204) {
      return null;
    }

    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await response.json()
      : await response.text();

    if (!response.ok) {
      const message =
        (data && (data.detail || data.error || JSON.stringify(data))) ||
        `Request failed (${response.status})`;
      throw new Error(message);
    }

    return data;
  }

  return {
    getToken,
    setToken,
    clearToken,
    get: (path) => request(path, { method: "GET" }),
    post: (path, body) =>
      request(path, {
        method: "POST",
        body: body instanceof FormData ? body : JSON.stringify(body || {}),
      }),
    put: (path, body) =>
      request(path, {
        method: "PUT",
        body: body instanceof FormData ? body : JSON.stringify(body || {}),
      }),
    del: (path) => request(path, { method: "DELETE" }),
  };
})();
