import { useEffect, useRef, useState } from "react";
import { api, type Business } from "../api";
import { useLoad, useTask } from "../hooks";
import { ErrorText } from "./Ui";

/** The customer's chat window. The answer arrives through polling, because the work happens in the background. */
export function Chat({ business, conversationId }: { business: Business; conversationId: string }) {
  const chat = useLoad(() => api.conversation(conversationId), conversationId, 1200);
  const [text, setText] = useState("");
  const task = useTask();
  const end = useRef<HTMLDivElement>(null);

  const messages = chat.data?.messages ?? [];
  const typing = chat.data?.typing ?? false;
  const busy = task.busy || typing || !chat.data;

  useEffect(() => {
    if (end.current?.parentElement) end.current.parentElement.scrollTop = end.current.offsetTop;
  }, [messages.length, typing]);

  async function send(message: string) {
    if (busy || !message.trim()) return;
    if (await task.run(() => api.sendMessage(conversationId, message))) setText("");
    await chat.reload();
  }

  return (
    <section className="chat" aria-label={`Chat with ${business.name}`}>
      <header>
        <strong>{business.name}</strong>
        <span>Support assistant</span>
      </header>
      <div className="messages" aria-live="polite">
        <p className="bubble agent">{business.welcome}</p>
        {messages.map((message) => (
          <div key={message.id} className={`bubble ${message.role}`}>
            {message.text}
            {message.sources.length > 0 && (
              <small>From the help article: {message.sources.map((source) => source.title).join(", ")}</small>
            )}
          </div>
        ))}
        {typing && (
          <p className="bubble agent dots" aria-label="Writing an answer">
            <i />
            <i />
            <i />
          </p>
        )}
        <div ref={end} />
      </div>
      <div className="suggestions">
        {business.suggestions.map((suggestion) => (
          <button key={suggestion} disabled={busy} onClick={() => send(suggestion)}>
            {suggestion}
          </button>
        ))}
      </div>
      <ErrorText>{task.error ?? chat.error}</ErrorText>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          send(text);
        }}
      >
        <input
          aria-label="Your message"
          placeholder="Write a message"
          maxLength={2000}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button className="primary" disabled={busy || !text.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}
