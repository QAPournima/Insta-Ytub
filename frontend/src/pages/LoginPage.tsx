import { FormEvent, useState } from "react";
import { Clapperboard, Sparkles } from "lucide-react";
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
      <form className="card stack login-card" onSubmit={onSubmit}>
        <div className="brand-mark large"><Clapperboard size={28} /></div>
        <h1>AI Video Studio</h1>
        <p className="muted">Sign in to create, review, and publish channel-ready videos.</p>
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        <button className="btn" type="submit">
          <Sparkles size={16} />
          Enter studio
        </button>
        {error ? <p className="muted">{error}</p> : null}
      </form>
    </div>
  );
}
