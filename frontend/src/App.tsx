import { FormEvent, useMemo, useState } from "react";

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

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

const SUGGESTED_PROMPTS = [
  "How do I deploy with Orion?",
  "What does the Growth plan include?",
  "How do rolling deployments handle health checks?",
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
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.startsWith("data: "));

  return lines.map((line) => JSON.parse(line.slice(6)) as StreamEvent);
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canSend = input.trim().length > 0 && !isStreaming;
  const hasMessages = messages.length > 0;

  const assistantCount = useMemo(
    () => messages.filter((message) => message.role === "assistant").length,
    [messages],
  );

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
    setMessages((current) => [...current, userMessage, assistantMessage]);

    try {
      const response = await fetch(`${API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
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
    } catch (caughtError) {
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
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await sendMessage(input);
  }

  return (
    <div className="shell">
      <div className="backdrop backdrop-grid" />
      <div className="backdrop backdrop-glow" />

      <main className="layout">
        <section className="hero">
          <p className="eyebrow">AI Engineer Portfolio Project</p>
          <h1>Orion Support Assistant</h1>
          <p className="lede">
            A streaming RAG chatbot grounded in a fictional CI/CD knowledge base.
            Ask deployment, pricing, troubleshooting, or API questions and watch
            the answer arrive token by token with cited sources.
          </p>

          <div className="hero-cards">
            <article>
              <span>{assistantCount.toString().padStart(2, "0")}</span>
              <p>assistant replies in this session</p>
            </article>
            <article>
              <span>SSE</span>
              <p>real-time token streaming over FastAPI</p>
            </article>
            <article>
              <span>RAG</span>
              <p>Groq + ChromaDB + sentence-transformers</p>
            </article>
          </div>
        </section>

        <section className="chat-panel">
          <div className="panel-header">
            <div>
              <p className="panel-label">Live Demo</p>
              <h2>Ask Orion</h2>
            </div>
            <div className={`status-pill ${isStreaming ? "live" : "idle"}`}>
              {isStreaming ? "Streaming" : "Ready"}
            </div>
          </div>

          {!hasMessages ? (
            <div className="empty-state">
              <p>Start with one of these questions:</p>
              <div className="prompt-grid">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    className="prompt-chip"
                    onClick={() => void sendMessage(prompt)}
                    disabled={isStreaming}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message) => (
                <article
                  key={message.id}
                  className={`message-card ${message.role}`}
                >
                  <div className="message-meta">
                    <span>{message.role === "user" ? "You" : "Assistant"}</span>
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
                  <p>{message.content || (isStreaming ? "Thinking..." : "")}</p>
                </article>
              ))}
            </div>
          )}

          <form className="composer" onSubmit={handleSubmit}>
            <label className="composer-label" htmlFor="message">
              Message
            </label>
            <textarea
              id="message"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about deployments, pricing, troubleshooting, or API behavior..."
              rows={4}
              disabled={isStreaming}
            />
            <div className="composer-footer">
              <p>
                {conversationId
                  ? `Conversation active: ${conversationId.slice(0, 8)}...`
                  : "New conversation will be created on first message."}
              </p>
              <button type="submit" disabled={!canSend}>
                {isStreaming ? "Streaming..." : "Send question"}
              </button>
            </div>
          </form>

          {error ? <div className="error-banner">{error}</div> : null}
        </section>
      </main>
    </div>
  );
}