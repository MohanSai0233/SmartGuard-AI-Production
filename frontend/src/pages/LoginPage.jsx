import { useState } from "react";
import ParticleRays from "../components/ParticleRays.jsx";
import { apiFetch } from "../api.js";

export default function LoginPage({ onLogin, initialError = "" }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(initialError);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const response = await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        let message = "Sign-in failed. Check your email and password.";
        try {
          const result = await response.json();
          if (response.status === 401) {
            message = "Invalid email or password.";
          } else if (typeof result.detail === "string") {
            message = result.detail;
          }
        } catch {
          if (response.status === 401) {
            message = "Invalid email or password.";
          } else {
            message = `Sign-in failed (HTTP ${response.status}).`;
          }
        }
        throw new Error(message);
      }

      const result = await response.json();
      setPassword("");
      onLogin(result.user);
    } catch (requestError) {
      setError(requestError.message || "Could not reach the sign-in service.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <ParticleRays />
      <section className="login-card" aria-labelledby="login-title">
        <img className="login-logo" src="/logo.svg" alt="SmartGuard AI" />
        <p className="eyebrow">WORKPLACE SAFETY INTELLIGENCE</p>
        <h1 id="login-title">Sign in to SmartGuard-AI</h1>
        <p className="login-description">
          Sign in to access live PPE monitoring.
        </p>
        <form className="login-form" onSubmit={handleSubmit}>
          <label htmlFor="email">Email</label>
          <input
            autoComplete="email"
            id="email"
            placeholder="operator@smartguard.ai"
            onChange={(event) => setEmail(event.target.value)}
            required
            type="email"
            value={email}
          />
          <label htmlFor="password">Password</label>
          <input
            autoComplete="current-password"
            id="password"
            placeholder="Enter your password"
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />
          {error && (
            <p className="dashboard-error" role="alert">
              {error}
            </p>
          )}
          <button
            className="primary-button"
            disabled={submitting}
            type="submit"
          >
            {submitting ? "Signing in..." : "Sign In"}
          </button>
        </form>
        <p className="login-note">
          Accounts are created by an administrator. Contact your administrator
          if you need access.
        </p>
      </section>
    </main>
  );
}
