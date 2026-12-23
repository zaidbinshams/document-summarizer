const API_URL = import.meta.env.VITE_API_URL;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options) {
  let response;

  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new ApiError(
      "Can't reach the server. It may still be starting, so please try again in a minute."
    );
  }

  // While the server is starting, the host may send a web page instead of JSON.
  const data = await response.json().catch(() => null);

  if (!response.ok || !data) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : "The server isn't available right now. Please try again in a minute.";

    throw new ApiError(message, response.status);
  }

  return data;
}

function postJson(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

// The free server sleeps when nobody uses it. Calling it when the page opens
// lets it start while the user is still choosing a file.
export function wakeServer() {
  request("/health").catch(() => {});
}

export function extractDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  return request("/api/extract", { method: "POST", body: formData });
}

export function summarize(text, length) {
  return postJson("/api/summarize", { text, length });
}

export function askQuestion(documentId, question) {
  return postJson("/api/ask", { document_id: documentId, question });
}
