import { type FormEvent, useState } from "react";
import { api, type SearchResult } from "../api";
import { ErrorText, PageHead } from "../components/Ui";
import { useLoad, useTask } from "../hooks";

export function Knowledge() {
  const documents = useLoad(api.documents, "documents");
  const remove = useTask();

  return (
    <>
      <PageHead title="Knowledge">The agent answers questions only from these help articles.</PageHead>
      <div className="split">
        <div className="stack">
          <ErrorText>{documents.error ?? remove.error}</ErrorText>
          {documents.data?.length === 0 && <p className="card empty">No articles yet. Add your first one.</p>}
          {documents.data?.map((document) => (
            <article key={document.id} className="card article">
              <header>
                <h2>{document.title}</h2>
                <button
                  className="link danger"
                  disabled={remove.busy}
                  aria-label={`Delete ${document.title}`}
                  onClick={() => {
                    if (confirm(`Delete "${document.title}"? The agent will stop using it.`))
                      remove.run(() => api.deleteDocument(document.id)).then(documents.reload);
                  }}
                >
                  Delete
                </button>
              </header>
              <p>{document.content}</p>
            </article>
          ))}
        </div>
        <div className="stack">
          <AddArticle onAdded={documents.reload} />
          <TestSearch />
        </div>
      </div>
    </>
  );
}

function AddArticle({ onAdded }: { onAdded: () => void }) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const task = useTask();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await task.run(() => api.addDocument(title, content))) {
      setTitle("");
      setContent("");
      onAdded();
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>Add an article</h2>
      <label>
        Title
        <input required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label>
        Text
        <textarea required rows={6} maxLength={50000} value={content} onChange={(e) => setContent(e.target.value)} />
      </label>
      <ErrorText>{task.error}</ErrorText>
      <button className="primary" disabled={task.busy}>
        Add article
      </button>
    </form>
  );
}

function TestSearch() {
  const [question, setQuestion] = useState("");
  const [results, setResults] = useState<SearchResult[]>();
  const task = useTask();

  function submit(event: FormEvent) {
    event.preventDefault();
    task.run(async () => setResults(await api.search(question)));
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>Test the search</h2>
      <label>
        Ask a question like a customer
        <input required maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} />
      </label>
      <button disabled={task.busy}>Search</button>
      <ErrorText>{task.error}</ErrorText>
      {results?.length === 0 && <p className="hint">Nothing matches. The agent would say that it does not know.</p>}
      {results?.map((result) => (
        <p key={result.text} className="found">
          <strong>{result.title}</strong> <span>{Math.round(result.score * 100)}% match</span>
          <br />
          {result.text}
        </p>
      ))}
    </form>
  );
}
