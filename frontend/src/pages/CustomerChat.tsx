import { type FormEvent, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";
import { Chat } from "../components/Chat";
import { ErrorText } from "../components/Ui";
import { useLoad, useTask } from "../hooks";

/** The page a business shares with its customers: /chat/<business> */
export function CustomerChat() {
  const { slug = "" } = useParams();
  const saved = `safedesk-chat-${slug}`;
  const business = useLoad(() => api.business(slug), slug);
  const [chatId, setChatId] = useState(sessionStorage.getItem(saved));
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const task = useTask();

  function start(event: FormEvent) {
    event.preventDefault();
    task.run(async () => {
      const { id } = await api.startChat(slug, name, email);
      sessionStorage.setItem(saved, id);
      setChatId(id);
    });
  }

  if (!business.data) return <ErrorText>{business.error}</ErrorText>;
  return (
    <div className="chat-page">
      {chatId ? (
        <Chat business={business.data} conversationId={chatId} />
      ) : (
        <form className="card form" onSubmit={start}>
          <h1>Chat with {business.data.name}</h1>
          <p>{business.data.welcome}</p>
          <label>
            Your name
            <input required maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label>
            Your email
            <input required type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <ErrorText>{task.error}</ErrorText>
          <button className="primary" disabled={task.busy}>
            Start chat
          </button>
        </form>
      )}
    </div>
  );
}
