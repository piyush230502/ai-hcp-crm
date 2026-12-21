const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

async function requestJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      credentials: "same-origin",
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });
  } catch (error) {
    throw new Error(
      "Could not connect to the API. Make sure the backend is running and the Vite proxy target is correct.",
      { cause: error },
    );
  }

  if (response.status === 401 && typeof unauthorizedHandler === "function") {
    unauthorizedHandler();
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.text();
      try {
        const payload = JSON.parse(body);
        if (typeof payload?.detail === "string") {
          message = payload.detail;
        } else if (Array.isArray(payload?.detail) && payload.detail[0]?.msg) {
          message = payload.detail[0].msg;
        }
      } catch {
        if (response.status === 502) {
          message =
            "API returned 502 Bad Gateway. Check that the backend is running at the Vite proxy target (http://127.0.0.1:8000) and inspect its logs.";
        } else if (body.trim()) {
          message = body.trim().slice(0, 300);
        }
      }
    } catch {
      // Keep the status-based message if the response body cannot be read.
    }
    throw new Error(message);
  }

  return response.json();
}

export const interactionApi = {
  chatWithAgent(payload) {
    return requestJson("/agent/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createInteraction(payload) {
    return requestJson("/interactions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateInteraction(interactionId, payload) {
    return requestJson(`/interactions/${interactionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  listInteractions(params = {}) {
    const query = new URLSearchParams(params).toString();
    return requestJson(`/interactions${query ? `?${query}` : ""}`);
  },
  getInteraction(interactionId) {
    return requestJson(`/interactions/${interactionId}`);
  },
  clearFormState() {
    return requestJson("/interactions/clear", {
      method: "POST",
    });
  },
  previewUnsaved(payload) {
    return requestJson("/interactions/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  previewSaved(interactionId) {
    return requestJson(`/interactions/${interactionId}/preview`);
  },
};
