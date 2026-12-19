import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch, apiUrl } from "../api.js";

const DEFAULT_CAMERA_MESSAGE =
  "Start the camera to view live PPE detections from the backend.";

export default function Dashboard({ onLogout, user }) {
  const [activeTab, setActiveTab] = useState("video");
  const [cameraState, setCameraState] = useState("stopped");
  const [cameraError, setCameraError] = useState("");
  const [streamUrl, setStreamUrl] = useState("");
  const [alerts, setAlerts] = useState([]);
  const [alertError, setAlertError] = useState("");
  const [loadingAlerts, setLoadingAlerts] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [videoResult, setVideoResult] = useState(null);
  const [logoutError, setLogoutError] = useState("");
  const cameraActiveRef = useRef(false);

  const fetchAlerts = useCallback(async () => {
    setLoadingAlerts(true);
    try {
      const response = await apiFetch("/api/alerts");
      if (!response.ok) {
        throw new Error(`Backend returned HTTP ${response.status}`);
      }

      const data = await response.json();
      setAlerts(Array.isArray(data.alerts) ? data.alerts : []);
      setAlertError("");
    } catch (error) {
      setAlertError(`Could not load alerts: ${error.message}`);
    } finally {
      setLoadingAlerts(false);
    }
  }, []);

  useEffect(() => {
    fetchAlerts();
    const intervalId = window.setInterval(fetchAlerts, 10000);
    return () => window.clearInterval(intervalId);
  }, [fetchAlerts]);

  useEffect(
    () => () => {
      if (cameraActiveRef.current) {
        cameraActiveRef.current = false;
        apiFetch("/api/stop-camera", { method: "POST" }).catch(
          (error) => {
            console.error("Could not stop the camera during page cleanup:", error);
          },
        );
      }
    },
    [],
  );

  function startCamera() {
    cameraActiveRef.current = true;
    setCameraError("");
    setCameraState("connecting");
    setStreamUrl(apiUrl(`/api/live-camera?started=${Date.now()}`));
  }

  async function stopCamera() {
    const wasActive = cameraActiveRef.current;
    cameraActiveRef.current = false;
    setCameraState("stopping");
    setCameraError("");

    try {
      const response = await apiFetch("/api/stop-camera", {
        method: "POST",
      });
      if (!response.ok) {
        throw new Error(`Backend returned HTTP ${response.status}`);
      }

      setCameraState("stopped");
    } catch (error) {
      if (wasActive) {
        setCameraError(
          `The browser stream was closed, but the backend stop request failed: ${error.message}`,
        );
        setCameraState("error");
      } else {
        setCameraState("stopped");
      }
    } finally {
      setStreamUrl("");
    }
  }

  function handleStreamLoad() {
    if (cameraActiveRef.current) {
      setCameraError("");
      setCameraState("live");
    }
  }

  function handleStreamError() {
    if (!cameraActiveRef.current) return;

    cameraActiveRef.current = false;
    setCameraState("error");
    setCameraError(
      "The camera stream could not be opened. Check the backend and camera connection.",
    );
    setStreamUrl("");
    apiFetch("/api/stop-camera", { method: "POST" }).catch(
      (error) => {
        console.error("Could not release the camera after a stream error:", error);
      },
    );
  }

  async function handleVideoSubmit(event) {
    event.preventDefault();
    if (!selectedFile) {
      setUploadStatus("Choose a video file first.");
      return;
    }

    setUploading(true);
    setUploadStatus("Uploading video and running detection...");
    setVideoResult(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      const response = await apiFetch("/api/analyze-video", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        let detail = `Backend returned HTTP ${response.status}`;
        try {
          const errorData = await response.json();
          if (typeof errorData.detail === "string") detail = errorData.detail;
        } catch {
          // Keep the HTTP status message when the response has no JSON body.
        }
        throw new Error(detail);
      }

      const result = await response.json();
      setVideoResult(result);
      setUploadStatus("Detection completed.");
    } catch (error) {
      setUploadStatus(`Could not analyze the video: ${error.message}`);
    } finally {
      setUploading(false);
    }
  }

  async function handleLogout() {
    if (cameraActiveRef.current) await stopCamera();
    setLogoutError("");

    try {
      const response = await apiFetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) {
        throw new Error(`Backend returned HTTP ${response.status}`);
      }
      onLogout();
    } catch (error) {
      setLogoutError(`Could not sign out: ${error.message}`);
    }
  }

  const ppeSummary = videoResult?.ppe_summary;
  const ppeCompliancePercent =
    ppeSummary?.people_detected > 0
      ? Math.round((ppeSummary.compliant / ppeSummary.people_detected) * 100)
      : null;

  const metrics = [
    {
      label: "Camera status",
      value: cameraState === "live" ? "01" : "00",
      detail:
        cameraState === "live"
          ? "Connected"
          : cameraState === "error"
            ? "Disconnected"
            : cameraState === "connecting"
              ? "Connecting..."
              : "Stopped",
    },
    {
      label: "Video PPE compliance",
      value: ppeCompliancePercent === null ? "--" : `${ppeCompliancePercent}%`,
      detail:
        !ppeSummary
          ? "Upload a video to analyze"
          : ppeSummary.people_detected === 0
            ? "No people detected"
            : `${ppeSummary.compliant} of ${ppeSummary.people_detected} person-frames compliant`,
    },
    {
      label: "Recent alerts",
      value: String(alerts.length).padStart(2, "0"),
      detail: alertError ? "Unable to refresh" : "From alert database",
    },
  ];

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div className="brand-link" aria-label="SmartGuard AI">
          <img src="/logo.svg" alt="SmartGuard AI" />
        </div>
        <div className="header-actions">
          <span className="header-status">
            <span className="status-dot" />
            Safety monitoring
          </span>
          <span className="header-status">{user?.email}</span>
          <button
            className="quiet-button"
            onClick={handleLogout}
            type="button"
          >
            Sign out
          </button>
        </div>
      </header>

      <section className="dashboard-content">
        {logoutError && (
          <p className="dashboard-error" role="alert">
            {logoutError}
          </p>
        )}
        <div className="page-heading">
          <div>
            <p className="eyebrow">OVERVIEW</p>
            <h1>Safety dashboard</h1>
            <p className="muted-copy">
              Monitor personal protective equipment and site activity.
            </p>
          </div>
          <span className="site-chip">Main facility</span>
        </div>

        <section className="metrics-grid" aria-label="Safety metrics">
          {metrics.map((metric) => (
            <article className="metric-card" key={metric.label}>
              <p>{metric.label}</p>
              <strong>{metric.value}</strong>
              <span>{metric.detail}</span>
            </article>
          ))}
        </section>

        <nav className="dashboard-tabs" aria-label="Dashboard sections">
          <button
            className={`dashboard-tab${activeTab === "video" ? " active" : ""}`}
            onClick={() => setActiveTab("video")}
            type="button"
          >
            PPE Video Detection
          </button>
          <button
            className={`dashboard-tab${activeTab === "camera" ? " active" : ""}`}
            onClick={() => setActiveTab("camera")}
            type="button"
          >
            Live Camera
          </button>
          <button
            className={`dashboard-tab${activeTab === "alerts" ? " active" : ""}`}
            onClick={() => setActiveTab("alerts")}
            type="button"
          >
            Recent Alerts
          </button>
        </nav>

        {activeTab === "video" && (
          <section className="camera-panel" aria-labelledby="video-title">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">VIDEO ANALYSIS</p>
                <h2 id="video-title">Upload a video for PPE detection</h2>
              </div>
            </div>
            <form className="video-upload-form" onSubmit={handleVideoSubmit}>
              <input
                accept="video/*"
                aria-label="Choose a video to analyze"
                className="video-file-input"
                onChange={(event) =>
                  setSelectedFile(event.target.files?.[0] || null)
                }
                required
                type="file"
              />
              <button
                className="primary-button action-button"
                disabled={uploading}
                type="submit"
              >
                {uploading ? "Analyzing..." : "Run PPE Detection"}
              </button>
            </form>
            {uploadStatus && (
              <p className="dashboard-message" aria-live="polite">
                {uploadStatus}
              </p>
            )}
            {videoResult && (
              <div className="video-result">
                <p>
                  <strong>Frames processed:</strong>{" "}
                  {videoResult.frames_processed}
                </p>
                <p className="eyebrow">PPE SUMMARY ACROSS VIDEO FRAMES</p>
                <div className="detection-badges" aria-label="PPE summary">
                  <span className="detection-badge">
                    People: {videoResult.ppe_summary.people_detected}
                  </span>
                  <span className="detection-badge">
                    Compliant: {videoResult.ppe_summary.compliant}
                  </span>
                  <span className="detection-badge">
                    Needs check: {videoResult.ppe_summary.needs_check}
                  </span>
                  <span className="detection-badge">
                    Missing helmets: {videoResult.ppe_summary.missing_helmet}
                  </span>
                  <span className="detection-badge">
                    Missing vests: {videoResult.ppe_summary.missing_vest}
                  </span>
                </div>
                <p className="feed-caption">
                  PPE totals count person detections per frame, not unique
                  workers.
                </p>
                <div className="detection-badges" aria-label="Detection counts">
                  {Object.entries(videoResult.detections || {}).map(
                    ([label, count]) => (
                      <span className="detection-badge" key={label}>
                        {label}: {count}
                      </span>
                    ),
                  )}
                  {Object.keys(videoResult.detections || {}).length === 0 && (
                    <span className="muted-copy">No detections found.</span>
                  )}
                </div>
                <video
                  className="processed-video"
                  controls
                  crossOrigin="use-credentials"
                  preload="metadata"
                  src={apiUrl(videoResult.output_video_url)}
                >
                  Your browser does not support video playback.
                </video>
              </div>
            )}
          </section>
        )}

        {activeTab === "camera" && (
          <section className="camera-panel" aria-labelledby="camera-title">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">LIVE MONITORING</p>
                <h2 id="camera-title">Camera 01</h2>
              </div>
              <span className="live-label">
                <span
                  className={`status-dot${cameraState === "live" ? "" : " offline"}`}
                />
                {cameraState === "live" ? "LIVE" : cameraState.toUpperCase()}
              </span>
            </div>

            <div className="camera-actions">
              {cameraState === "live" ||
              cameraState === "connecting" ||
              cameraState === "stopping" ? (
                <button
                  className="quiet-button action-button"
                  disabled={
                    cameraState === "connecting" || cameraState === "stopping"
                  }
                  onClick={stopCamera}
                  type="button"
                >
                  {cameraState === "stopping"
                    ? "Stopping..."
                    : "Stop Live Camera"}
                </button>
              ) : (
                <button
                  className="primary-button action-button"
                  onClick={startCamera}
                  type="button"
                >
                  Start Live Camera
                </button>
              )}
              <span className="dashboard-message" aria-live="polite">
                {cameraError ||
                  (cameraState === "live"
                    ? "Live camera stream active."
                    : cameraState === "connecting"
                      ? "Connecting to camera..."
                      : cameraState === "stopping"
                        ? "Releasing camera..."
                        : DEFAULT_CAMERA_MESSAGE)}
              </span>
            </div>

            <div className="camera-feed">
              {streamUrl && (
                <img
                  alt="Live camera feed with PPE detection annotations"
                  crossOrigin="use-credentials"
                  onError={handleStreamError}
                  onLoad={handleStreamLoad}
                  src={streamUrl}
                />
              )}
              {cameraState !== "live" && (
                <div className="camera-empty-state">
                  <span className="camera-icon" aria-hidden="true">
                    ◉
                  </span>
                  <strong>
                    {cameraState === "error"
                      ? "Camera unavailable"
                      : "Camera feed"}
                  </strong>
                  <span>
                    {cameraError || "Start the camera to see the live detection feed."}
                  </span>
                </div>
              )}
            </div>
            <p className="feed-caption">
              The camera runs only while the live stream is active.
            </p>
          </section>
        )}

        {activeTab === "alerts" && (
          <section className="camera-panel" aria-labelledby="alerts-title">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">DATABASE</p>
                <h2 id="alerts-title">Recent alerts</h2>
              </div>
              <button
                className="quiet-button"
                disabled={loadingAlerts}
                onClick={fetchAlerts}
                type="button"
              >
                {loadingAlerts ? "Refreshing..." : "Refresh"}
              </button>
            </div>

            {alertError ? (
              <p className="dashboard-error" role="alert">
                {alertError}
              </p>
            ) : alerts.length === 0 ? (
              <p className="muted-copy">No recent alerts.</p>
            ) : (
              <div className="alert-list">
                {alerts.map((alert) => (
                  <article className="alert-row" key={alert.id}>
                    <div>
                      <strong>{alert.event_type || "Safety alert"}</strong>
                      <p>{alert.description || "No description provided."}</p>
                    </div>
                    <div className="alert-meta">
                      <span
                        className={`severity-badge severity-${String(
                          alert.severity || "info",
                        ).toLowerCase()}`}
                      >
                        {alert.severity || "INFO"}
                      </span>
                      <time>{alert.timestamp || ""}</time>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </section>
    </main>
  );
}
