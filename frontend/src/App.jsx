import { useEffect, useState } from "react";
import "./App.css";
import {
  checkBackendHealth,
  startConversation,
  submitDiagnosticAnswer,
  completeDiagnostic,
  getConversationSession,
  getConversation,
} from "./services/api";

const supportTopics = [
  {
    icon: "💡",
    title: "App control",
    description: "Light not responding in the app",
    prompt: "My Sternet Smart app cannot control my light.",
  },
  {
    icon: "🔊",
    title: "Voice control",
    description: "Alexa or Google Home issues",
    prompt: "My smart light is not responding to voice commands.",
  },
  {
    icon: "📶",
    title: "Pairing & setup",
    description: "Help connecting a new device",
    prompt: "I need help pairing my Sternet Smart device.",
  },
  {
    icon: "☁️",
    title: "Cloud connectivity",
    description: "Online or remote control problems",
    prompt: "My cloud-based remote control is not working.",
  },
];

function App() {
  const [message, setMessage] = useState("");
  const [previewStatus, setPreviewStatus] = useState("");
  const [backendStatus, setBackendStatus] = useState("checking");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [conversation, setConversation] = useState(null);
  const [safetyEscalation, setSafetyEscalation] = useState(null);
  const [apiError, setApiError] = useState("");
  const [isAnswerSubmitting, setIsAnswerSubmitting] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [actionAttempted, setActionAttempted] = useState("");
  const [resolutionStatus, setResolutionStatus] = useState("unsure");
  const [completionResult, setCompletionResult] = useState(null);
  const [isRecoveringConversation, setIsRecoveringConversation] =
    useState(true);

  useEffect(() => {
    let active = true;

    checkBackendHealth()
      .then((health) => {
        if (active) {
          setBackendStatus(
            health?.status === "ok" ? "connected" : "unavailable",
          );
        }
      })
      .catch(() => {
        if (active) {
          setBackendStatus("unavailable");
        }
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;

    async function restoreSavedConversation() {
      const session = getConversationSession();

      if (!session) {
        setIsRecoveringConversation(false);
        return;
      }

      try {
        const saved = await getConversation(session.conversationId);

        if (!active) return;

        setConversation({
          conversationId: saved.conversation_id,
          intent: saved.intent,
          matchedChannels: saved.matched_channels,
          nextQuestion: saved.next_question,
          progress: saved.progress,
          status: saved.status,
          readyForDiagnostic:
            saved.status === "active" &&
            saved.progress?.state === "ready_for_diagnostic",
        });

        if (saved.status === "active") {
          setPreviewStatus(
            "Your previous support conversation has been restored.",
          );
        }
      } catch (error) {
        if (active) {
          setApiError(
            `Unable to restore your previous conversation. ${error.message}`,
          );
        }
      } finally {
        if (active) {
          setIsRecoveringConversation(false);
        }
      }
    }

    restoreSavedConversation();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;

    async function restoreSavedConversation() {
      const session = getConversationSession();

      if (!session) {
        setIsRecoveringConversation(false);
        return;
      }

      try {
        const saved = await getConversation(session.conversationId);

        if (!active) return;

        setConversation({
          conversationId: saved.conversation_id,
          intent: saved.intent,
          matchedChannels: saved.matched_channels,
          nextQuestion: saved.next_question,
          progress: saved.progress,
          status: saved.status,
          readyForDiagnostic:
            saved.status === "active" &&
            saved.progress?.state === "ready_for_diagnostic",
        });

        if (saved.status === "active") {
          setPreviewStatus(
            "Your previous support conversation has been restored.",
          );
        }
      } catch (error) {
        if (active) {
          setApiError(
            `Unable to restore your previous conversation. ${error.message}`,
          );
        }
      } finally {
        if (active) {
          setIsRecoveringConversation(false);
        }
      }
    }

    restoreSavedConversation();

    return () => {
      active = false;
    };
  }, []);

  function handleTopicSelect(prompt) {
    setMessage(prompt);
    setPreviewStatus("");
  }

  async function handleSubmit(event) {
    event.preventDefault();

    const customerMessage = message.trim();

    if (!customerMessage || isSubmitting) {
      return;
    }

    setIsSubmitting(true);
    setApiError("");
    setPreviewStatus("");
    setConversation(null);
    setSafetyEscalation(null);
    setCompletionResult(null);
    setActionAttempted("");
    setResolutionStatus("unsure");

    try {
      const result = await startConversation(customerMessage);

      if (result.status === "conversation_started") {
        setConversation({
          conversationId: result.conversation_id,
          intent: result.intent,
          nextQuestion: result.next_question,
          status: "active",
        });

        setPreviewStatus("Your support conversation has started successfully.");
      } else if (result.status === "clarification_required") {
        setPreviewStatus(
          result.clarifying_question ||
            "Please provide more information about your issue.",
        );
      } else if (result.status === "critical_safety_escalation") {
        setSafetyEscalation(result);
        setPreviewStatus(
          "Important: Your issue requires immediate human support.",
        );
      } else {
        setPreviewStatus("SmartAssist returned an unexpected response.");
      }
    } catch (error) {
      setApiError(error.message);
    } finally {
      setIsSubmitting(false);
    }
  }
  async function handleDiagnosticAnswer(option) {
    if (!conversation?.nextQuestion || isAnswerSubmitting) {
      return;
    }

    setIsAnswerSubmitting(true);
    setApiError("");

    try {
      const result = await submitDiagnosticAnswer(
        conversation.conversationId,
        conversation.nextQuestion.question_key,
        option.value,
      );

      if (result.status === "answer_recorded") {
        setConversation((current) => ({
          ...current,
          nextQuestion: result.next_question,
          progress: result.progress,
          readyForDiagnostic: false,
        }));
      } else if (result.status === "ready_for_diagnostic") {
        setConversation((current) => ({
          ...current,
          nextQuestion: null,
          progress: result.progress,
          readyForDiagnostic: true,
        }));
      } else {
        setApiError("Unexpected diagnostic response received.");
      }
    } catch (error) {
      setApiError(error.message);
    } finally {
      setIsAnswerSubmitting(false);
    }
  }
  async function handleCompleteDiagnostic(event) {
    event.preventDefault();

    if (!conversation?.conversationId || isCompleting) {
      return;
    }

    setIsCompleting(true);
    setApiError("");

    try {
      const result = await completeDiagnostic(
        conversation.conversationId,
        actionAttempted,
        resolutionStatus,
      );

      setCompletionResult(result);

      setConversation((current) => ({
        ...current,
        completed: result.status === "diagnostic_completed",
      }));
    } catch (error) {
      setApiError(error.message);
    } finally {
      setIsCompleting(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">S</div>

          <div className="brand-copy">
            <span className="brand-name">Sternet Smart</span>
            <span className="brand-product">SMARTASSIST AI</span>
          </div>
        </div>

        <div className="header-status" role="status" aria-live="polite">
          <span className={`status-dot status-dot-${backendStatus}`}></span>

          {backendStatus === "checking"
            ? "Checking backend..."
            : backendStatus === "connected"
              ? "Backend connected"
              : "Backend unavailable"}
        </div>
      </header>

      <main className="main-layout">
        <section className="support-content">
          <div className="welcome-section">
            <div className="eyebrow">
              <span className="sparkle">✦</span>
              SMART LIGHTING SUPPORT
            </div>

            <h1>
              How can we help
              <span> you today?</span>
            </h1>

            <p className="welcome-description">
              Tell us what's happening with your smart lighting. SmartAssist
              will help identify the issue and guide you through the next steps.
            </p>
          </div>

          <section className="topics-section">
            <div className="section-heading">
              <h2>What do you need help with?</h2>
              <span>Choose a topic</span>
            </div>

            <div className="topics-grid">
              {supportTopics.map((topic) => (
                <button
                  className={`topic-card ${
                    message === topic.prompt ? "topic-selected" : ""
                  }`}
                  key={topic.title}
                  type="button"
                  onClick={() => handleTopicSelect(topic.prompt)}
                >
                  <span className="topic-icon" aria-hidden="true">
                    {topic.icon}
                  </span>

                  <span className="topic-title">{topic.title}</span>

                  <span className="topic-description">{topic.description}</span>

                  <span className="topic-arrow" aria-hidden="true">
                    →
                  </span>
                </button>
              ))}
            </div>
          </section>

          <section className="message-section">
            <div className="section-heading">
              <h2>Or describe your problem</h2>
              <span>AI-assisted support</span>
            </div>

            <form className="message-form" onSubmit={handleSubmit}>
              <label className="visually-hidden" htmlFor="customer-message">
                Describe your smart lighting problem
              </label>

              <textarea
                id="customer-message"
                value={message}
                onChange={(event) => {
                  setMessage(event.target.value);
                  setPreviewStatus("");
                }}
                placeholder="Example: My smart light works in the app, but Alexa cannot control it..."
                maxLength={1000}
                rows={4}
              />

              <div className="composer-footer">
                <span className="character-count">
                  {message.length}/1000 characters
                </span>

                <button
                  className="send-button"
                  type="submit"
                  disabled={
                    isSubmitting || isRecoveringConversation || !message.trim()
                  }
                >
                  {isRecoveringConversation
                    ? "Restoring conversation..."
                    : isSubmitting
                      ? "Starting support..."
                      : "Start support"}

                  {!isSubmitting && !isRecoveringConversation && (
                    <span aria-hidden="true">→</span>
                  )}
                </button>
              </div>
            </form>

            {previewStatus && (
              <p className="preview-status" role="status">
                {previewStatus}
              </p>
            )}

            {apiError && (
              <p className="preview-status" role="alert">
                {apiError}
              </p>
            )}
            {safetyEscalation && (
              <section className="safety-escalation-card" role="alert">
                <span className="safety-escalation-label">
                  IMPORTANT SAFETY ALERT
                </span>

                <h2>Human support is required</h2>

                <p>
                  SmartAssist has identified a potentially serious safety
                  concern. Do not continue ordinary troubleshooting.
                </p>

                <div className="safety-recommendation">
                  <h3>Recommended next action</h3>

                  <p>{safetyEscalation.recommended_next_action}</p>
                </div>

                {safetyEscalation.case_id && (
                  <p className="safety-case-id">
                    Support case: <strong>{safetyEscalation.case_id}</strong>
                  </p>
                )}

                <p className="safety-case-status">
                  {safetyEscalation.case_saved
                    ? "Your safety support case was saved."
                    : "Your support case could not be confirmed as saved. Please use the company's established human-support channel."}
                </p>
              </section>
            )}

            {conversation?.nextQuestion && (
              <section className="diagnostic-card">
                <div className="diagnostic-header">
                  <span className="diagnostic-label">
                    SMARTASSIST DIAGNOSTICS
                  </span>
                  <span className="diagnostic-indicator">Active</span>
                </div>

                <h2>{conversation.nextQuestion.question}</h2>

                <p className="diagnostic-description">
                  Select the option that best describes your situation.
                </p>

                <div className="diagnostic-options">
                  {conversation.nextQuestion.options.map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      className="diagnostic-option"
                      disabled={isAnswerSubmitting}
                      onClick={() => handleDiagnosticAnswer(option)}
                    >
                      <span>{option.label}</span>
                      <span aria-hidden="true">→</span>
                    </button>
                  ))}
                </div>

                {isAnswerSubmitting && (
                  <p className="diagnostic-loading" role="status">
                    Saving your answer...
                  </p>
                )}
              </section>
            )}

            {conversation?.readyForDiagnostic && (
              <>
                <section className="diagnostic-card">
                  <span className="diagnostic-label">
                    DIAGNOSTIC QUESTIONS COMPLETED
                  </span>

                  <h2>Thank you for your answers.</h2>

                  <p className="diagnostic-description">
                    SmartAssist has collected the information needed to prepare
                    your diagnostic recommendation.
                  </p>
                </section>

                {!completionResult && (
                  <form
                    className="diagnostic-card completion-form"
                    onSubmit={handleCompleteDiagnostic}
                  >
                    <span className="diagnostic-label">FINAL SUPPORT STEP</span>

                    <h2>Did this resolve your problem?</h2>

                    <p className="diagnostic-description">
                      Please tell us the outcome of your troubleshooting
                      experience.
                    </p>

                    <div className="resolution-options">
                      {[
                        { value: "resolved", label: "Yes, resolved" },
                        {
                          value: "unresolved",
                          label: "No, still not working",
                        },
                        { value: "unsure", label: "Not sure" },
                      ].map((option) => (
                        <label className="resolution-option" key={option.value}>
                          <input
                            type="radio"
                            name="resolution"
                            value={option.value}
                            checked={resolutionStatus === option.value}
                            onChange={(event) =>
                              setResolutionStatus(event.target.value)
                            }
                          />
                          <span>{option.label}</span>
                        </label>
                      ))}
                    </div>

                    <label className="action-label" htmlFor="action-attempted">
                      What action did you try? (Optional)
                    </label>

                    <textarea
                      id="action-attempted"
                      className="action-textarea"
                      value={actionAttempted}
                      onChange={(event) =>
                        setActionAttempted(event.target.value)
                      }
                      maxLength={500}
                      rows={3}
                      placeholder="Describe any steps you tried..."
                    />

                    <button
                      className="send-button"
                      type="submit"
                      disabled={isCompleting}
                    >
                      {isCompleting
                        ? "Creating support case..."
                        : "Complete support"}
                    </button>
                  </form>
                )}
              </>
            )}

            {completionResult && (
              <section
                className="diagnostic-card completion-result"
                role="status"
              >
                <span className="diagnostic-label">SUPPORT CASE UPDATE</span>

                <h2>
                  {completionResult.status === "diagnostic_completed"
                    ? "Your diagnostic journey is complete."
                    : "Your support case has been saved."}
                </h2>

                {completionResult.case_id && (
                  <p>
                    Support case ID: <strong>{completionResult.case_id}</strong>
                  </p>
                )}

                <p className="diagnostic-description">
                  {completionResult.status ===
                  "support_case_saved_linkage_pending"
                    ? "Your support case has been saved. Its conversation linkage is pending recovery."
                    : completionResult.support_follow_up_required
                      ? "Human support follow-up is required."
                      : "Your diagnostic support case has been recorded."}
                </p>

                {completionResult.recommended_next_action && (
                  <div className="recommendation-text">
                    <h3>Recommended next step</h3>
                    <p>{completionResult.recommended_next_action}</p>
                  </div>
                )}
              </section>
            )}
            {conversation?.status === "handed_off" && (
              <section className="diagnostic-card completion-result">
                <span className="diagnostic-label">SUPPORT HANDOFF</span>
                <h2>Your conversation has been sent to human support.</h2>
                <p className="diagnostic-description">
                  Your previous support case is awaiting human support review.
                </p>
              </section>
            )}

            {conversation?.status === "completed" && (
              <section className="diagnostic-card completion-result">
                <span className="diagnostic-label">CONVERSATION COMPLETED</span>
                <h2>Your previous support conversation is complete.</h2>
              </section>
            )}
            <p className="privacy-note">
              Your support journey starts here. Never share your Wi-Fi password,
              account password or verification codes in chat.
            </p>
          </section>
        </section>

        <aside className="help-sidebar">
          <div className="assistant-card">
            <div className="assistant-avatar">✦</div>

            <span className="assistant-label">YOUR AI ASSISTANT</span>

            <h2>Meet SmartAssist</h2>

            <p>
              A smart support companion designed to understand your lighting
              problems and guide you through structured troubleshooting.
            </p>
          </div>

          <div className="guidance-card">
            <h3>Before we begin</h3>

            <div className="guidance-item">
              <span className="guidance-number">01</span>
              <p>Describe exactly what is happening.</p>
            </div>

            <div className="guidance-item">
              <span className="guidance-number">02</span>
              <p>Answer the diagnostic questions accurately.</p>
            </div>

            <div className="guidance-item">
              <span className="guidance-number">03</span>
              <p>Contact human support when additional help is needed.</p>
            </div>
          </div>

          <div className="safety-card">
            <span className="safety-icon">🔒</span>

            <div>
              <h3>Your safety matters</h3>
              <p>
                SmartAssist will not ask for your account or home Wi-Fi
                passwords.
              </p>
            </div>
          </div>
        </aside>
      </main>

      <footer className="app-footer">
        <span>© Sternet Smart · SmartAssist AI</span>
        <span>AI-powered customer support</span>
      </footer>
    </div>
  );
}

export default App;
