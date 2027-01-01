const API_BASE = "";

const SESSION_KEY = "smartassist_conversation_session";

/**
 * Custom API error with HTTP status and retry information.
 */
export class ApiError extends Error {
  constructor(message, status, retryAfter = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

/**
 * Central API request handler.
 */
/**
 * Return customer-friendly messages for common API failures.
 */
function getApiErrorMessage(status, retryAfter) {
  switch (status) {
    case 400:
      return "Your request is invalid. Please check and try again.";

    case 401:
      return "Your conversation session is no longer authorized. Please start a new support conversation.";

    case 404:
      return "Your saved conversation could not be found.";

    case 409:
      return "Your conversation has changed. Please refresh the page to restore the latest diagnostic progress.";

    case 422:
      return "That answer was not accepted. Please select one of the available options.";

    case 429:
      return retryAfter
        ? `Too many requests. Please wait ${retryAfter} seconds before trying again.`
        : "Too many requests. Please wait before trying again.";

    case 503:
      return "SmartAssist is temporarily unavailable. Please try again later.";

    case 0:
      return "Unable to connect to SmartAssist. Check your connection and try again.";

    default:
      return status >= 500
        ? "SmartAssist encountered a technical problem. Please try again later."
        : "Something went wrong. Please try again.";
  }
}

/**
 * Central API request handler.
 */
async function apiRequest(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        ...(options.body
          ? {
              "Content-Type": "application/json",
            }
          : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(getApiErrorMessage(0), 0);
  }

  const contentType = response.headers.get("content-type") || "";

  let data = null;

  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      throw new ApiError(
        "SmartAssist returned an unreadable response.",
        response.status,
      );
    }
  }

  if (!response.ok) {
    const retryAfter = response.headers.get("Retry-After");

    throw new ApiError(
      getApiErrorMessage(response.status, retryAfter),
      response.status,
      retryAfter,
    );
  }

  return {
    status: response.status,
    data,
  };
}

/**
 * Save conversation credentials for the current browser session.
 */
export function saveConversationSession(conversationId, accessToken) {
  if (!conversationId || !accessToken) {
    throw new Error("Valid conversation credentials are required.");
  }

  sessionStorage.setItem(
    SESSION_KEY,
    JSON.stringify({
      conversationId,
      accessToken,
    }),
  );
}

/**
 * Retrieve the saved conversation session.
 */
export function getConversationSession() {
  const savedSession = sessionStorage.getItem(SESSION_KEY);

  if (!savedSession) {
    return null;
  }

  try {
    const session = JSON.parse(savedSession);

    if (
      typeof session.conversationId !== "string" ||
      typeof session.accessToken !== "string" ||
      !session.conversationId ||
      !session.accessToken
    ) {
      clearConversationSession();
      return null;
    }

    return session;
  } catch {
    clearConversationSession();
    return null;
  }
}

/**
 * Clear conversation credentials.
 */
export function clearConversationSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

/**
 * Start a new Gemini-powered conversation.
 */
export async function startConversation(message) {
  const result = await apiRequest("/api/v1/conversations", {
    method: "POST",
    body: JSON.stringify({ message }),
  });

  const data = result.data;

  if (data?.status === "conversation_started") {
    saveConversationSession(
      data.conversation_id,
      data.conversation_access_token,
    );
  } else {
    clearConversationSession();
  }

  return data;
}

/**
 * Retrieve an existing authenticated conversation.
 */
export async function getConversation(conversationId) {
  const session = getConversationSession();

  if (!session || session.conversationId !== conversationId) {
    throw new Error("No valid conversation session was found.");
  }

  try {
    const result = await apiRequest(
      `/api/v1/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: "GET",
        headers: {
          "X-Conversation-Token": session.accessToken,
        },
      },
    );

    return result.data;
  } catch (error) {
    if (error.status === 401) {
      clearConversationSession();
    }

    throw error;
  }
}

/**
 * Submit an answer to the pending diagnostic question.
 */
export async function submitDiagnosticAnswer(
  conversationId,
  questionKey,
  answer,
) {
  const session = getConversationSession();

  if (!session || session.conversationId !== conversationId) {
    throw new Error("No valid conversation session was found.");
  }

  try {
    const result = await apiRequest(
      `/api/v1/conversations/${encodeURIComponent(conversationId)}/answers`,
      {
        method: "POST",
        headers: {
          "X-Conversation-Token": session.accessToken,
        },
        body: JSON.stringify({
          question_key: questionKey,
          answer,
        }),
      },
    );

    return result.data;
  } catch (error) {
    if (error.status === 401) {
      clearConversationSession();
    }

    throw error;
  }
}

/**
 * Complete diagnostics and generate a support case.
 */
export async function completeDiagnostic(
  conversationId,
  actionAttempted,
  resolutionStatus,
) {
  const session = getConversationSession();

  if (!session || session.conversationId !== conversationId) {
    throw new Error("No valid conversation session was found.");
  }

  try {
    const result = await apiRequest(
      `/api/v1/conversations/${encodeURIComponent(conversationId)}/complete`,
      {
        method: "POST",
        headers: {
          "X-Conversation-Token": session.accessToken,
        },
        body: JSON.stringify({
          action_attempted: actionAttempted || null,
          resolution_status: resolutionStatus,
        }),
      },
    );

    return result.data;
  } catch (error) {
    if (error.status === 401) {
      clearConversationSession();
    }

    throw error;
  }
}

/**
 * Check backend availability.
 */
export async function checkBackendHealth() {
  const result = await apiRequest("/health", {
    method: "GET",
  });

  return result.data;
}
