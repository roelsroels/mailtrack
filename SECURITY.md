# Security and privacy

Treat the tracker database as personal data: it can contain message recipients, subjects, IP addresses, timestamps and client metadata. Use image-load disclosure and appropriate consent for your circumstances. Minimize retention and restrict access. An open count is an estimate, never proof of reading or exact recipient identity/location.

Production Compose requires an API key, publishes only to localhost, runs nonroot and retains container capability/filesystem/resource restrictions. The supplied reverse proxy exposes only rate-limited GET pixel retrieval; management APIs, dashboards and central-dashboard data are restricted to a trusted subnet. The detail HTML endpoint relies on these proxy restrictions rather than API authentication. Protect database backups and the server-side dashboard key include. Never commit `.env`, private overrides, mail sources, GeoIP databases, messages, credentials, logs or backups.

Only enable proxy-header trust behind a proxy that overwrites incoming forwarding headers and prevents direct untrusted application access. A GeoIP CDN-header fallback exists for trusted proxy deployments; do not forward client-supplied country headers as trusted location evidence. The Mac helpers use Keychain for the API key and private local draft state.

Apple privacy fetches, recognized scanners, Defender/bot classifications and ambiguous requests are not reads. The application does not attempt to circumvent privacy proxies, image blockers, or organization security controls. Maps use local outlines and an optional local database; no fetch IP/coordinate is transmitted to a map provider.

Use the dependency lockfiles and successful CI/container scans before upgrades. Scans fail on fixable HIGH and CRITICAL OS/language vulnerabilities; findings should be fixed rather than hidden to pass a badge. A scan does not patch existing hosts. Rebuild and recreate deployed containers explicitly.

For vulnerability reports, use GitHub's private vulnerability reporting feature when enabled. Do not put credentials, recipient data or real tracked-message URLs in public issues. Synthetic examples should use documentation domains/IPs.
