import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";

type Role = "user" | "assistant";

type ChatMessage = {
  id: string;
  role: Role;
  content: string;
  sources: string[];
};

type StreamEvent =
  | { type: "token"; token: string }
  | { type: "done"; conversation_id: string; sources: string[] };

type DocumentSummary = {
  source: string;
  chunks: number;
};

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

const ACCEPTED_UPLOAD_TYPES = ".md,.markdown,.txt,.pdf";

const SUGGESTED_PROMPTS = [
  "How do rolling deployments handle health checks?",
  "What does the Growth plan include?",
  "How should I troubleshoot pipeline timeout failures?",
  "Show me the FBB deployment quickstart in simple steps.",
];

function createMessage(role: Role, content: string): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    sources: [],
  };
}

function readSseEvents(chunk: string): StreamEvent[] {
  const lines = chunk
    .replace(/\r/g, "")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.startsWith("data: "));

  const events: StreamEvent[] = [];

  for (const line of lines) {
    try {
      events.push(JSON.parse(line.slice(6)) as StreamEvent);
    } catch {
      // Ignore malformed lines and keep streaming.
    }
  }

  return events;
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeAssistantId, setActiveAssistantId] = useState<string | null>(null);

  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const messageListRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const turnAnchorIdRef = useRef<string | null>(null);

  const canSend = input.trim().length > 0 && !isStreaming;
  const hasMessages = messages.length > 0;

  const assistantCount = useMemo(
    () => messages.filter((message) => message.role === "assistant").length,
    [messages],
  );

  const userCount = useMemo(
    () => messages.filter((message) => message.role === "user").length,
    [messages],
  );

  useEffect(() => {
    const container = messageListRef.current;
    if (!container) {
      return;
    }

    // When a new turn starts, align that question to the top of the log so a
    // long assistant reply reads from its beginning instead of jumping to the
    // tail. We keep nudging it up as tokens stream in (until it reaches the
    // top), then release so the user can scroll freely.
    const anchorId = turnAnchorIdRef.current;
    if (!anchorId) {
      return;
    }

    const anchor = container.querySelector<HTMLElement>(
      `[data-message-id="${anchorId}"]`,
    );
    if (!anchor) {
      return;
    }

    const offset =
      anchor.getBoundingClientRect().top - container.getBoundingClientRect().top;
    if (offset > 1) {
      container.scrollTop += offset;
    } else {
      turnAnchorIdRef.current = null;
    }
  }, [messages, isStreaming]);

  async function loadDocuments() {
    try {
      const response = await fetch(`${API_BASE_URL}/documents`);
      if (!response.ok) {
        return;
      }
      const data = (await response.json()) as { documents: DocumentSummary[] };
      setDocuments(data.documents ?? []);
    } catch {
      // Silent: the knowledge base panel is optional context, not critical.
    }
  }

  useEffect(() => {
    void loadDocuments();
  }, []);

  async function handleFileSelected(event: FormEvent<HTMLInputElement>) {
    const target = event.currentTarget;
    const file = target.files?.[0];
    if (!file) {
      return;
    }

    setUploadError(null);
    setUploadStatus(`Indexing ${file.name}...`);
    setIsUploading(true);

    try {
      const body = new FormData();
      body.append("file", file);

      const response = await fetch(`${API_BASE_URL}/documents`, {
        method: "POST",
        body,
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data?.detail ?? "Upload failed.");
      }

      setUploadStatus(data.message ?? `Indexed ${file.name}.`);
      await loadDocuments();
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "Upload failed.";
      setUploadError(message);
      setUploadStatus(null);
    } finally {
      setIsUploading(false);
      // Reset the input so selecting the same file again re-triggers change.
      target.value = "";
    }
  }

  async function handleDeleteDocument(source: string) {
    setUploadError(null);
    try {
      const response = await fetch(
        `${API_BASE_URL}/documents/${encodeURIComponent(source)}`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "Delete failed.");
      }
      setUploadStatus(`Removed ${source} from the index.`);
      await loadDocuments();
    } catch (caughtError) {
      const message =
        caughtError instanceof Error ? caughtError.message : "Delete failed.";
      setUploadError(message);
    }
  }

  function stopStreaming() {
    if (!abortControllerRef.current) {
      return;
    }

    abortControllerRef.current.abort();
  }

  function clearConversation() {
    if (isStreaming) {
      stopStreaming();
    }

    setMessages([]);
    setConversationId(null);
    setError(null);
    setActiveAssistantId(null);
  }

  async function sendMessage(messageText: string) {
    const trimmed = messageText.trim();
    if (!trimmed || isStreaming) {
      return;
    }

    const userMessage = createMessage("user", trimmed);
    const assistantMessage = createMessage("assistant", "");

    setError(null);
    setIsStreaming(true);
    setInput("");
    setActiveAssistantId(assistantMessage.id);
    turnAnchorIdRef.current = userMessage.id;
    setMessages((current) => [...current, userMessage, assistantMessage]);

    try {
      const controller = new AbortController();
      abortControllerRef.current = controller;

      const response = await fetch(`${API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        signal: controller.signal,
        body: JSON.stringify({
          message: trimmed,
          conversation_id: conversationId,
        }),
      });

      if (!response.ok || !response.body) {
        const details = await response.text();
        throw new Error(details || "The server did not return a stream.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });

        while (buffer.includes("\n\n")) {
          const separatorIndex = buffer.indexOf("\n\n");
          const rawEvent = buffer.slice(0, separatorIndex);
          buffer = buffer.slice(separatorIndex + 2);

          for (const event of readSseEvents(rawEvent)) {
            if (event.type === "token") {
              setMessages((current) =>
                current.map((message) =>
                  message.id === assistantMessage.id
                    ? { ...message, content: message.content + event.token }
                    : message,
                ),
              );
              continue;
            }

            setConversationId(event.conversation_id);
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantMessage.id
                  ? { ...message, sources: event.sources }
                  : message,
              ),
            );
          }
        }
      }

      for (const event of readSseEvents(buffer)) {
        if (event.type === "done") {
          setConversationId(event.conversation_id);
          setMessages((current) =>
            current.map((message) =>
              message.id === assistantMessage.id
                ? { ...message, sources: event.sources }
                : message,
            ),
          );
        }
      }
    } catch (caughtError) {
      if (caughtError instanceof DOMException && caughtError.name === "AbortError") {
        setMessages((current) =>
          current.map((entry) =>
            entry.id === assistantMessage.id && entry.content.trim().length === 0
              ? {
                  ...entry,
                  content: "Response stopped.",
                }
              : entry,
          ),
        );
        return;
      }

      const message =
        caughtError instanceof Error
          ? caughtError.message
          : "Unexpected UI error.";

      setError(message);
      setMessages((current) =>
        current.map((entry) =>
          entry.id === assistantMessage.id
            ? {
                ...entry,
                content:
                  "The assistant could not complete that response. Check that the FastAPI server is running and reachable from the UI.",
              }
            : entry,
        ),
      );
    } finally {
      setIsStreaming(false);
      setActiveAssistantId(null);
      abortControllerRef.current = null;
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await sendMessage(input);
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }

    event.preventDefault();

    if (!canSend) {
      return;
    }

    void sendMessage(input);
  }

  return (
    <div className="city-shell">
      <div className="noise-layer" />
      <div className="scanline-layer" />
      <div className="sun-layer" />

      <main className="city-layout">
        <section className="intro-panel">
          <p className="tagline">FBB // KNOWLEDGE NET</p>
          <h1>FBB Knowledge Hub</h1>
          <p>
            AI Assistant for Developer Support, powered by RAG (Retrieval-Augmented
            Generation) over the FBB knowledge base. Ask a question and a live
            streaming assistant answers with cited passages on deploys, pricing,
            APIs, and troubleshooting.
          </p>

          <div className="stat-grid">
            <article>
              <span>{userCount.toString().padStart(2, "0")}</span>
              <p>user prompts sent</p>
            </article>
            <article>
              <span>{assistantCount.toString().padStart(2, "0")}</span>
              <p>assistant replies streamed</p>
            </article>
            <article>
              <span>SSE</span>
              <p>realtime event stream over FastAPI</p>
            </article>
          </div>

          <div className="upload-panel">
            <div className="upload-head">
              <p className="console-label">Knowledge Base</p>
              <h2>Upload Documents</h2>
            </div>
            <p className="upload-copy">
              Add .md, .txt, or .pdf files. They are chunked, embedded, and indexed
              instantly so the assistant can cite them in answers.
            </p>

            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPTED_UPLOAD_TYPES}
              className="upload-input"
              onChange={handleFileSelected}
              disabled={isUploading}
            />
            <button
              type="button"
              className="control upload-button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploading}
            >
              {isUploading ? "Indexing..." : "Select File to Index"}
            </button>

            {uploadStatus ? <p className="upload-status">{uploadStatus}</p> : null}
            {uploadError ? <p className="upload-error">{uploadError}</p> : null}

            {documents.length > 0 ? (
              <ul className="doc-list">
                {documents.map((doc) => (
                  <li key={doc.source}>
                    <span className="doc-name">{doc.source}</span>
                    <span className="doc-chunks">{doc.chunks} chunks</span>
                    <button
                      type="button"
                      className="doc-remove"
                      onClick={() => void handleDeleteDocument(doc.source)}
                      aria-label={`Remove ${doc.source}`}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="doc-empty">No documents indexed yet.</p>
            )}
          </div>
        </section>

        <section className="chat-console">
          <header className="console-head">
            <div className="console-heading">
              <p className="console-label">Interactive Assistant</p>
              <h2>Developer Support Chat</h2>
              <div
                className={`console-status ${isStreaming ? "live" : "idle"}`}
                role="status"
                aria-live="polite"
              >
                <span className="state-dot" aria-hidden="true" />
                <span>{isStreaming ? "Generating response" : "Ready"}</span>
              </div>
            </div>

            <div className="console-controls">
              <button
                type="button"
                className={`control danger halt-stream ${isStreaming ? "is-active" : ""}`}
                onClick={stopStreaming}
                disabled={!isStreaming}
                tabIndex={isStreaming ? 0 : -1}
                aria-hidden={!isStreaming}
              >
                Halt Stream
              </button>
              <button
                type="button"
                className="control"
                onClick={clearConversation}
                disabled={!hasMessages}
              >
                Clear Log
              </button>
            </div>
          </header>

          {!hasMessages ? (
            <div className="empty-console">
              <p>Load a starter prompt to begin:</p>
              <div className="prompt-wall">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    className="prompt-card"
                    onClick={() => void sendMessage(prompt)}
                    disabled={isStreaming}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="message-list" ref={messageListRef}>
              {messages.map((message) => (
                <article
                  key={message.id}
                  data-message-id={message.id}
                  className={`message-row ${message.role}`}
                >
                  <div className="message-head">
                    <span>{message.role === "user" ? "Operator" : "FBB AI"}</span>
                    {message.role === "assistant" && message.sources.length > 0 ? (
                      <div className="source-list">
                        {message.sources.map((source) => (
                          <span key={source} className="source-pill">
                            {source}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </div>
                  <p>
                    {message.content ? (
                      message.content
                    ) : isStreaming && activeAssistantId === message.id ? (
                      <span className="synthesizing" aria-label="Synthesizing answer">
                        Synthesizing answer
                        <span className="synthesizing-dots" aria-hidden="true">
                          <span className="synthesizing-dot" />
                          <span className="synthesizing-dot" />
                          <span className="synthesizing-dot" />
                        </span>
                      </span>
                    ) : (
                      ""
                    )}
                  </p>
                </article>
              ))}
            </div>
          )}

          <form className="composer" onSubmit={handleSubmit}>
            <label htmlFor="message">Prompt</label>
            <div className={`composer-field ${isStreaming ? "is-loading" : ""}`}>
              <textarea
                id="message"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={handleComposerKeyDown}
                placeholder="Ask FBB anything about deployment, pricing, troubleshooting, or APIs..."
                rows={4}
                disabled={isStreaming}
              />
            </div>

            <div className="composer-foot">
              <p>
                {conversationId
                  ? `Session ID: ${conversationId.slice(0, 8)}...`
                  : "No active session yet. Your first prompt starts one."}
              </p>
              <button type="submit" disabled={!canSend}>
                {isStreaming ? "Streaming..." : "Transmit"}
              </button>
            </div>

            <p className="hint">Enter sends. Shift+Enter creates a new line.</p>
          </form>

          {error ? <div className="error-banner">{error}</div> : null}
        </section>
      </main>

      <footer className="app-footer">
        <span className="app-footer-brand">FBB // Knowledge Net</span>
        <a className="app-footer-mail" href="mailto:baguioferdinand@gmail.com">
          baguioferdinand@gmail.com
        </a>
      </footer>
    </div>
  );
}
