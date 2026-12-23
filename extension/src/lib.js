// Pure logic shared by popup.js and options.js. ES module, no dependencies.

export const DEFAULT_BASE_URL = "http://localhost:8000";

export const SETUP_REQUIRED_MESSAGE =
  "Backend not configured. Open Options and paste your server URL (and API key) to get started.";

/** True when the user has saved a non-empty backend URL in the extension options. */
export function isBaseUrlConfigured(baseUrl) {
  return typeof baseUrl === "string" && baseUrl.trim() !== "";
}

/**
 * Normalize a user-entered backend base URL.
 * - Trims whitespace and strips trailing slashes.
 * - Accepts only http:// and https:// origins (path must be empty or "/").
 * - Prepends http:// when no scheme is given.
 * Throws Error on anything unparseable or non-http(s).
 */
export function normalizeBaseUrl(input) {
  let raw = (input || "").trim();
  if (!raw) return DEFAULT_BASE_URL;
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(raw) && !/^https?:\/\//i.test(raw)) {
    throw new Error("Only http:// and https:// URLs are allowed");
  }
  if (!/^https?:\/\//i.test(raw)) raw = "http://" + raw;
  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL — expected something like http://localhost:8000");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("Only http:// and https:// URLs are allowed");
  }
  return url.origin;
}

export function buildStatsUrl(base, trackingId) {
  return `${normalizeBaseUrl(base)}/stats/${encodeURIComponent(trackingId)}`;
}

export function buildDashboardUrl(base, trackingId) {
  return `${normalizeBaseUrl(base)}/dashboard/${encodeURIComponent(trackingId)}`;
}

/** True when the message exists but no pixel requests have been recorded. */
export function isEmptyStats(stats) {
  return !stats || stats.total_requests === 0;
}

/**
 * Map a fetch outcome to a human-readable error message.
 * Pass the HTTP status code, or null/undefined for a network failure.
 */
export function mapError(status) {
  if (status === null || status === undefined) {
    return "Could not reach the server — check the API base URL and that the backend is running";
  }
  if (status === 401 || status === 403) {
    return "Unauthorized (401) — check the API key in the extension options";
  }
  if (status === 404) {
    return "Unknown tracking id — no message was registered with this id";
  }
  return `Request failed (HTTP ${status})`;
}

/**
 * Build the alert list shown above the stats. Returns an array of strings.
 */
export function deriveAlerts(stats) {
  const alerts = [];
  if (!stats) return alerts;
  if (stats.prefetch_ignored > 0) {
    alerts.push(
      `${stats.prefetch_ignored} open${stats.prefetch_ignored === 1 ? " was" : "s were"} ` +
        "proxy prefetches and ignored"
    );
  }
  const byClass = stats.by_classification || {};
  if ((byClass.apple_mpp || 0) > 0) {
    alerts.push("Apple MPP detected — open timing unreliable");
  }
  if ((byClass.google_image_proxy || 0) > 0) {
    alerts.push("Gmail image proxy detected — opens are proxied and may be cached");
  }
  if (stats.sender_views > 0) {
    alerts.push(`${stats.sender_views} sender self-view${stats.sender_views === 1 ? "" : "s"} excluded`);
  }
  if (stats.total_requests > 0 && stats.distinct_reads === 0) {
    alerts.push("No genuine reads yet");
  }
  return alerts;
}

/**
 * Normalize an API event object into a plain view model for the events table.
 * Returns {time, classification, reason, country, counted}.
 */
export function formatEvent(event) {
  const geo = event && event.geo;
  return {
    time: event && event.occurred_at ? String(event.occurred_at) : "",
    classification: event && event.classification ? String(event.classification) : "unknown",
    reason: event && event.reason ? String(event.reason) : "",
    country: geo && geo.country ? String(geo.country) : "",
    counted: Boolean(event && event.counted),
  };
}

/** Last N events, normalized for display. */
export function recentEvents(stats, limit = 20) {
  const events = (stats && stats.events) || [];
  return events.slice(-limit).map(formatEvent);
}
