import { type FormEvent, useState } from "react";
import { type Action, api, type Mode, type NewAction, type Rule } from "../api";
import { ErrorText, PageHead } from "../components/Ui";
import { actionLabel } from "../format";
import { useLoad, useTask } from "../hooks";

const MODES: [Mode, string][] = [
  ["allow", "Always allow"],
  ["ask", "Ask a person"],
  ["block", "Never allow"],
];

export function Actions() {
  const actions = useLoad(api.actions, "actions");
  const [adding, setAdding] = useState(false);

  return (
    <>
      <PageHead title="Actions">
        What the agent may do through your own APIs. The rule is checked by code, so the AI cannot talk its way around it.
      </PageHead>
      <ErrorText>{actions.error}</ErrorText>
      <div className="stack">
        {actions.data?.map((action) => (
          <ActionCard key={action.id} action={action} onChange={actions.reload} />
        ))}
        {adding ? (
          <AddAction
            onClose={(added) => {
              setAdding(false);
              if (added) actions.reload();
            }}
          />
        ) : (
          <button className="add" onClick={() => setAdding(true)}>
            Add an action
          </button>
        )}
      </div>
    </>
  );
}

function ActionCard({ action, onChange }: { action: Action; onChange: () => void }) {
  const [rule, setRule] = useState<Rule>({
    mode: action.mode,
    limit_field: action.limit_field,
    limit_value: action.limit_value === null ? null : Number(action.limit_value),
  });
  const [saved, setSaved] = useState(rule);
  const task = useTask();
  const numbers = Object.entries(action.parameters.properties).filter(([, input]) => input.type === "number");
  const changed = JSON.stringify(rule) !== JSON.stringify(saved);

  async function save() {
    if (await task.run(() => api.changeRule(action.id, rule))) setSaved(rule);
  }

  return (
    <article className={`card action ${saved.mode}`}>
      <div className="about">
        <h2>{actionLabel(action.name)}</h2>
        <p>{action.description}</p>
        <code>
          {action.method} {action.url}
        </code>
        <button
          className="link danger"
          onClick={() => {
            if (confirm(`Delete "${actionLabel(action.name)}"?`))
              task.run(() => api.deleteAction(action.id)).then(onChange);
          }}
        >
          Delete
        </button>
      </div>
      <div className="rule">
        <div className="modes" role="radiogroup" aria-label={`Rule for ${actionLabel(action.name)}`}>
          {MODES.map(([mode, label]) => (
            <label key={mode} className={mode}>
              <input
                type="radio"
                name={action.id}
                checked={rule.mode === mode}
                onChange={() => setRule({ ...rule, mode })}
              />
              {label}
            </label>
          ))}
        </div>
        {rule.mode === "ask" && numbers.length > 0 && (
          <label className="limit">
            <input
              type="checkbox"
              checked={rule.limit_field !== null}
              onChange={(e) =>
                setRule({
                  ...rule,
                  limit_field: e.target.checked ? numbers[0][0] : null,
                  limit_value: e.target.checked ? (rule.limit_value ?? 0) : null,
                })
              }
            />
            Run alone up to
            <input
              type="number"
              min={0}
              aria-label="Automatic limit per customer per day"
              disabled={rule.limit_field === null}
              value={rule.limit_value ?? ""}
              onChange={(e) => setRule({ ...rule, limit_value: e.target.value === "" ? null : Number(e.target.value) })}
            />
            per customer per day
          </label>
        )}
        {changed && (
          <button className="primary" disabled={task.busy} onClick={save}>
            Save rule
          </button>
        )}
        <ErrorText>{task.error}</ErrorText>
      </div>
    </article>
  );
}

const EMPTY: NewAction = {
  name: "",
  description: "",
  method: "POST",
  url: "",
  parameters: [],
  authorization: null,
  mode: "ask",
  limit_field: null,
  limit_value: null,
};

function AddAction({ onClose }: { onClose: (added: boolean) => void }) {
  const [action, setAction] = useState(EMPTY);
  const task = useTask();
  const set = (change: Partial<NewAction>) => setAction({ ...action, ...change });
  const setInput = (index: number, change: object) =>
    set({ parameters: action.parameters.map((input, i) => (i === index ? { ...input, ...change } : input)) });

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await task.run(() => api.addAction(action))) onClose(true);
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>Add an action</h2>
      <div className="row">
        <label>
          Name
          <input required placeholder="cancel_order" pattern="[a-z][a-z0-9_]*" title="Small letters, numbers and _" value={action.name} onChange={(e) => set({ name: e.target.value })} />
        </label>
        <label className="wide">
          What it does (the agent reads this)
          <input required maxLength={500} value={action.description} onChange={(e) => set({ description: e.target.value })} />
        </label>
      </div>
      <div className="row">
        <label>
          Method
          <select value={action.method} onChange={(e) => set({ method: e.target.value })}>
            {["GET", "POST", "PUT", "PATCH", "DELETE"].map((method) => (
              <option key={method}>{method}</option>
            ))}
          </select>
        </label>
        <label className="wide">
          Address
          <input required placeholder="https://api.example.com/orders/{order_id}/cancel" value={action.url} onChange={(e) => set({ url: e.target.value })} />
        </label>
      </div>
      <fieldset>
        <legend>Inputs</legend>
        {action.parameters.map((input, index) => (
          <div className="row" key={index}>
            <input required aria-label="Input name" placeholder="order_id" pattern="[a-z][a-z0-9_]*" title="Small letters, numbers and _" value={input.name} onChange={(e) => setInput(index, { name: e.target.value })} />
            <select aria-label="Input type" value={input.type} onChange={(e) => setInput(index, { type: e.target.value })}>
              <option value="string">Text</option>
              <option value="number">Number</option>
              <option value="boolean">Yes or no</option>
            </select>
            <input className="wide" aria-label="Input description" placeholder="Description" value={input.description} onChange={(e) => setInput(index, { description: e.target.value })} />
            <button type="button" className="link danger" onClick={() => set({ parameters: action.parameters.filter((_, i) => i !== index) })}>
              Remove
            </button>
          </div>
        ))}
        <button type="button" onClick={() => set({ parameters: [...action.parameters, { name: "", type: "string", description: "", required: true }] })}>
          Add an input
        </button>
      </fieldset>
      <label>
        Authorization header, if your API needs one (saved encrypted, never shown again)
        <input type="password" autoComplete="off" value={action.authorization ?? ""} onChange={(e) => set({ authorization: e.target.value || null })} />
      </label>
      <p className="hint">New actions start with "Ask a person". You can change the rule after saving.</p>
      <ErrorText>{task.error}</ErrorText>
      <div className="buttons">
        <button className="primary" disabled={task.busy}>
          Add action
        </button>
        <button type="button" onClick={() => onClose(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}
