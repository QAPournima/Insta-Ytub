import { FormEvent, useState } from "react";
import { api } from "../api";

export function LoginPage({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [password, setPassword] = useState("change-me");
  const [error, setError] = useState("");

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api.login(password);
      onLoggedIn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    }
  }

  return (
    <div className="login-shell">
      <form className="card stack" onSubmit={onSubmit}>
        <h1>AI Video Studio</h1>
        <p className="muted">Sign in to the local workspace. Default password is in `.env.example`.</p>
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        <button className="btn" type="submit">Enter studio</button>
        {error ? <p className="muted">{error}</p> : null}
      </form>
    </div>
  );
}
