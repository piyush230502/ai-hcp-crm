const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function parseErrorMessage(response) {
  let message = `Request failed (${response.status})`;
  try {
    const body = await response.text();
    const payload = JSON.parse(body);
    if (typeof payload?.detail === "string") {
      message = payload.detail;
    } else if (Array.isArray(payload?.detail) && payload.detail[0]?.msg) {
      message = payload.detail[0].msg;
    }
  } catch {
    // Keep status-based fallback message.
  }
  return message;
}

export const authApi = {
  async checkSession() {
    const response = await fetch(`${API_BASE}/auth/session`, {
      method: "GET",
      credentials: "same-origin",
    });
    if (response.status === 401) {
      return { authenticated: false, expires_at: null };
    }
    if (!response.ok) {
      throw new Error(await parseErrorMessage(response));
    }
    return response.json();
  },

  async login(crmPassword) {
    let response;
    try {
      response = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ crm_password: crmPassword }),
      });
    } catch (error) {
      throw new Error(
        "Could not connect to the API. Make sure the backend is running.",
        { cause: error }
      );
    }
    if (!response.ok) {
      throw new Error(await parseErrorMessage(response));
    }
    return response.json();
  },

  async logout() {
    try {
      await fetch(`${API_BASE}/auth/logout`, {
        method: "POST",
        credentials: "same-origin",
      });
    } catch {
      // Clear local auth state even if network call fails.
    }
  },
};
