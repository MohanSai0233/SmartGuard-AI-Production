import { useCallback, useEffect, useRef, useState } from "react";
import PixelTrail from "./components/PixelTrail.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import { apiFetch } from "./api.js";

export default function App() {
  const [screen, setScreen] = useState("splash");
  const [user, setUser] = useState(null);
  const [authError, setAuthError] = useState("");
  const screenRef = useRef("splash");
  const timerRef = useRef(null);

  const beginFade = useCallback(() => {
    if (screenRef.current !== "splash") return;
    screenRef.current = "fading";
    setScreen("fading");
    timerRef.current = window.setTimeout(() => {
      screenRef.current = "checking";
      setScreen("checking");
    }, 600);
  }, []);

  useEffect(() => {
    timerRef.current = window.setTimeout(beginFade, 2400);
    return () => window.clearTimeout(timerRef.current);
  }, [beginFade]);

  useEffect(() => {
    function handleUnauthorized() {
      setUser(null);
      setAuthError("Your session has expired. Please sign in again.");
      setScreen("login");
    }

    window.addEventListener("smartguard:unauthorized", handleUnauthorized);
    return () =>
      window.removeEventListener("smartguard:unauthorized", handleUnauthorized);
  }, []);

  useEffect(() => {
    if (screen !== "checking") return undefined;

    let cancelled = false;
    async function restoreSession() {
      try {
        const response = await apiFetch("/api/auth/me");
        if (response.ok) {
          const result = await response.json();
          if (!cancelled) {
            setUser(result.user);
            setScreen("dashboard");
          }
          return;
        }

        if (response.status !== 401) {
          throw new Error(`Session check failed (HTTP ${response.status}).`);
        }
        if (!cancelled) setScreen("login");
      } catch (error) {
        if (!cancelled) {
          setAuthError(
            `Could not check your sign-in session: ${error.message}`,
          );
          setScreen("login");
        }
      }
    }

    restoreSession();
    return () => {
      cancelled = true;
    };
  }, [screen]);

  function handleLogin(authenticatedUser) {
    setUser(authenticatedUser);
    setAuthError("");
    setScreen("dashboard");
  }

  function handleLogout() {
    setUser(null);
    setScreen("login");
  }

  if (screen === "dashboard") {
    return <Dashboard onLogout={handleLogout} user={user} />;
  }

  if (screen === "login") {
    return <LoginPage initialError={authError} onLogin={handleLogin} />;
  }

  if (screen === "checking") {
    return (
      <main className="login-page" aria-live="polite">
        <section className="login-card">
          <p className="eyebrow">SECURE SESSION</p>
          <h1>Checking your access...</h1>
        </section>
      </main>
    );
  }

  return (
    <>
      {(screen === "splash" || screen === "fading") && (
        <button
          aria-label="Skip introduction and continue to sign in"
          className={`splash-screen${screen === "fading" ? " is-fading" : ""}`}
          onClick={beginFade}
          type="button"
        >
          <PixelTrail
            gridSize={50}
            trailSize={0.1}
            maxAge={500}
            interpolate={5}
            color="#A855F7"
            shape="square"
            gap={0.08}
            decay="fade"
            shine={0.6}
            glow={0.4}
            trailColor="#A855F7"
            gooeyFilter={{ strength: 2 }}
          />
          <span className="splash-copy">
            <strong>SmartGuard-AI</strong>
            <span>Initializing PPE Detection System... (Click to skip)</span>
          </span>
        </button>
      )}
    </>
  );
}
