import { type FormEvent, useState } from "react";

import { api } from "../api";
import type { User } from "../types";

const DEMO_USERS = [
  { email: "alice@example.com", name: "Alice", role: "Analyst, finance" },
  { email: "dan@example.com", name: "Dan", role: "Analyst, marketing" },
  { email: "bob@example.com", name: "Bob", role: "Data owner, trading" },
  { email: "fiona@example.com", name: "Fiona", role: "Data owner, finance" },
  { email: "carol@example.com", name: "Carol", role: "Admin, governance" },
];

export function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function signIn(addr: string, pw: string) {
    setBusy(true);
    setError(null);
    try {
      onLogin(await api.login(addr, pw));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void signIn(email, password);
  }

  return (
    <main className="login">
      <section className="login-card">
        <h1>Data Access Control Plane</h1>
        <p className="muted">Request, review and audit access to datasets.</p>

        <form onSubmit={handleSubmit} className="login-form">
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </label>
          <label className="field">
            <span>Password</span>
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          {error && (
            <p className="form-errors" role="alert">
              {error}
            </p>
          )}
          <button className="btn btn-primary" type="submit" disabled={busy}>
            Sign in
          </button>
        </form>

        <h2 className="login-demo-title">Try a demo account</h2>
        <ul className="login-demo">
          {DEMO_USERS.map((u) => (
            <li key={u.email}>
              <button type="button" disabled={busy} onClick={() => void signIn(u.email, "demo")}>
                <strong>{u.name}</strong>
                <span>{u.role}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
