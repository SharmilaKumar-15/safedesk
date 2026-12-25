import { useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";

export function SignIn({ onSignIn }: { onSignIn: (key: string) => void }) {
  const demo = useLoad(api.demoLogins, "demo");
  const [key, setKey] = useState("");

  return (
    <div className="signin">
      <div className="brand">
        <img src="/logo.svg" alt="" width="32" height="32" />
        SafeDesk
      </div>
      <h1>
        The support agent that
        <br />
        asks before it acts.
      </h1>
      <p className="lead">
        SafeDesk answers your customers from your own help articles. It does the simple things itself, and waits for your
        approval when money or bookings are at risk.
      </p>

      {demo.data && (
        <section>
          <h2>Choose a business to try</h2>
          <div className="choices">
            {demo.data.businesses.map((business) => (
              <button key={business.slug} onClick={() => onSignIn(business.key)}>
                <span>{business.industry}</span>
                <strong>{business.name}</strong>
                <em>Continue as {business.staff}</em>
              </button>
            ))}
          </div>
          {demo.data.simulated_model && (
            <p className="hint">
              Demo mode: a simple built-in model answers, so token counts and costs are simulated. The queue, safety
              rules, approvals and audit log are real.
            </p>
          )}
        </section>
      )}

      <form
        className="keyform"
        onSubmit={(event) => {
          event.preventDefault();
          if (key.trim()) onSignIn(key.trim());
        }}
      >
        <label htmlFor="key">{demo.data ? "Or sign in with a staff key" : "Sign in with your staff key"}</label>
        <div>
          <input id="key" type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} />
          <button className="primary" disabled={!key.trim()}>
            Sign in
          </button>
        </div>
      </form>
    </div>
  );
}
