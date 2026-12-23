import test from "node:test";
import assert from "node:assert/strict";

import {
  DEFAULT_BASE_URL,
  isBaseUrlConfigured,
  normalizeBaseUrl,
  buildStatsUrl,
  buildDashboardUrl,
  isEmptyStats,
  mapError,
  deriveAlerts,
  formatEvent,
  recentEvents,
} from "../src/lib.js";

// --- normalizeBaseUrl ---

test("empty input falls back to default", () => {
  assert.equal(normalizeBaseUrl(""), DEFAULT_BASE_URL);
  assert.equal(normalizeBaseUrl("   "), DEFAULT_BASE_URL);
  assert.equal(normalizeBaseUrl(null), DEFAULT_BASE_URL);
});

test("strips trailing slashes", () => {
  assert.equal(normalizeBaseUrl("http://localhost:8000/"), "http://localhost:8000");
  assert.equal(normalizeBaseUrl("https://tracker.example.com///"), "https://tracker.example.com");
});

test("prepends http when scheme missing", () => {
  assert.equal(normalizeBaseUrl("localhost:8000"), "http://localhost:8000");
});

test("keeps https", () => {
  assert.equal(normalizeBaseUrl("https://t.example.com"), "https://t.example.com");
});

test("rejects non-http schemes", () => {
  assert.throws(() => normalizeBaseUrl("ftp://x.example.com"), /http/);
  assert.throws(() => normalizeBaseUrl("file:///etc/passwd"), /http/);
});

test("rejects garbage", () => {
  assert.throws(() => normalizeBaseUrl("http://"), /Invalid/);
});

// --- URL building ---

test("buildStatsUrl", () => {
  assert.equal(
    buildStatsUrl("http://localhost:8000", "abc123"),
    "http://localhost:8000/stats/abc123"
  );
});

test("buildStatsUrl encodes the id", () => {
  assert.equal(
    buildStatsUrl("https://t.example.com/", "a b/c"),
    "https://t.example.com/stats/a%20b%2Fc"
  );
});

test("buildDashboardUrl", () => {
  assert.equal(
    buildDashboardUrl("http://localhost:8000", "x1"),
    "http://localhost:8000/dashboard/x1"
  );
});

// --- empty state ---

test("isEmptyStats true when zero requests", () => {
  assert.equal(isEmptyStats({ total_requests: 0 }), true);
  assert.equal(isEmptyStats(null), true);
});

test("isEmptyStats false with requests", () => {
  assert.equal(isEmptyStats({ total_requests: 3 }), false);
});

// --- error mapping ---

test("network error (no status)", () => {
  assert.match(mapError(null), /reach the server/);
  assert.match(mapError(undefined), /reach the server/);
});

test("401 mentions API key", () => {
  assert.match(mapError(401), /API key/i);
});

test("404 mentions unknown tracking id", () => {
  assert.match(mapError(404), /[Uu]nknown tracking id/);
});

test("other status is generic", () => {
  assert.match(mapError(500), /500/);
});

// --- alerts ---

const baseStats = {
  total_requests: 5,
  distinct_reads: 2,
  repeat_views: 1,
  sender_views: 0,
  proxy_refreshes: 0,
  prefetch_ignored: 0,
  by_classification: {},
  events: [],
};

test("no alerts for clean stats", () => {
  assert.deepEqual(deriveAlerts(baseStats), []);
  assert.deepEqual(deriveAlerts(null), []);
});

test("prefetch alert counts", () => {
  const a = deriveAlerts({ ...baseStats, prefetch_ignored: 2 });
  assert.ok(a.some((s) => /2 opens were proxy prefetches and ignored/.test(s)));
});

test("apple mpp alert", () => {
  const a = deriveAlerts({
    ...baseStats,
    by_classification: { apple_mpp: 1 },
  });
  assert.ok(a.some((s) => /Apple MPP detected/.test(s)));
});

test("sender views alert", () => {
  const a = deriveAlerts({ ...baseStats, sender_views: 1 });
  assert.ok(a.some((s) => /sender self-views? excluded/i.test(s)));
});

test("no genuine reads alert", () => {
  const a = deriveAlerts({ ...baseStats, distinct_reads: 0 });
  assert.ok(a.some((s) => /No genuine reads yet/.test(s)));
});

test("gmail proxy alert", () => {
  const a = deriveAlerts({
    ...baseStats,
    by_classification: { google_image_proxy: 3 },
  });
  assert.ok(a.some((s) => /Gmail image proxy/.test(s)));
});

// --- event formatting ---

test("formatEvent maps fields and geo", () => {
  const ev = formatEvent({
    occurred_at: "2024-06-01T12:00:00",
    classification: "human",
    reason: "no_proxy_or_bot_signals",
    geo: { country: "DE" },
    counted: true,
  });
  assert.equal(ev.time, "2024-06-01T12:00:00");
  assert.equal(ev.classification, "human");
  assert.equal(ev.country, "DE");
  assert.equal(ev.counted, true);
});

test("formatEvent tolerates missing fields", () => {
  const ev = formatEvent({});
  assert.equal(ev.classification, "unknown");
  assert.equal(ev.country, "");
  assert.equal(ev.counted, false);
});

test("recentEvents caps at 20 and handles missing events", () => {
  const many = { events: Array.from({ length: 30 }, (_, i) => ({ occurred_at: `t${i}` })) };
  assert.equal(recentEvents(many).length, 20);
  assert.equal(recentEvents(many)[0].time, "t10");
  assert.deepEqual(recentEvents({}), []);
});

test("isBaseUrlConfigured: only non-empty saved URLs count", () => {
  assert.equal(isBaseUrlConfigured(undefined), false);
  assert.equal(isBaseUrlConfigured(null), false);
  assert.equal(isBaseUrlConfigured(""), false);
  assert.equal(isBaseUrlConfigured("   "), false);
  assert.equal(isBaseUrlConfigured(DEFAULT_BASE_URL), true);
  assert.equal(isBaseUrlConfigured("https://tracker.example.com"), true);
});
