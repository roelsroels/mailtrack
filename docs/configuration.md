# Configuration

Environment variables use the `SET_` prefix. See `.env.example` and `smart_email_tracker/config.py`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `SET_DATABASE_URL` | local SQLite | Compose sets `sqlite:////data/tracker.db` |
| `SET_API_KEY` | unset in library | Required by production Compose; used for registration/stats |
| `SET_TRUST_PROXY_HEADERS` | true in library | Example `.env` defaults false; enable only behind an identity-overwriting trusted proxy |
| `SET_PIXEL_FORMAT` | gif | Actual pixel response body; supported gif/png API extensions are cosmetic |
| `SET_PREFETCH_WINDOW_SECONDS` | 10 | Excludes early proxy/nonhuman fetches after registration/supplied sent time |
| `SET_DEDUPE_WINDOW_SECONDS` | 300 | Repeated eligible fingerprint inside the window does not count again |
| `SET_TREAT_EARLY_HUMAN_OPENS_AS_PREFETCH` | false | Optionally exclude early normal-client classifications too |
| `SET_EXCLUDED_SENDER_IPS` | empty | JSON list of IPs/CIDRs |
| `SET_EXCLUDED_SENDER_USER_AGENTS` | empty | JSON list of sender UA substrings |
| `SET_EXCLUDED_SENDER_FINGERPRINTS` | empty | JSON list of sender fingerprints |
| `SET_EXTRA_BOT_USER_AGENTS` | empty | JSON list of extra scanner markers |
| `SET_GEOIP_DB_PATH` | unset | Optional local city-level MMDB; maps need coordinates |
| `SET_CORS_ORIGINS` | empty | JSON list of origins permitted for GET API access with X-API-Key |

Use JSON list syntax for list-valued environment variables, for example `SET_EXCLUDED_SENDER_IPS=["192.0.2.10"]`. No CORS origins are needed for ordinary remote image rendering. CORS is not a substitute for API authentication or network access controls.

Classification is heuristic. The `human` label means a recognizable client without matched proxy/bot signals, not verified reading. Apple privacy, recognized scanner/bot, Defender and ambiguous classifications never count. Google proxy loads are eligible outside the early prefetch window. Sender exclusions and dedupe still apply. Unidentified Microsoft infrastructure is conservatively filtered by the current heuristics; desktop/client signatures and IP ownership alone cannot prove a recipient open.
