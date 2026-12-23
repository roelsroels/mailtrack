# Apple Mail helpers

Install `mailtrack-compose` and `mailtrack-draft.applescript` in `~/bin/`. They require macOS Mail, Python 3, curl, osascript/JXA and Keychain command-line access. Grant Mail automation access when requested by macOS.

Configure the invocation environment (a shell profile or launcher wrapper):

```sh
export MAILTRACK_BASE_URL=https://tracker.example.com
export MAILTRACK_KEYCHAIN_SERVICE=mailtrack
# Optional: export MAILTRACK_PYTHON=/path/to/python3
```

Store the API key as a generic password in Keychain Access with the service name above and the account equal to your Mac username. Keep the key out of scripts, command histories and repository files.

Compose an email in Apple Mail, set its recipient/subject, and save it with Command-S. Run `~/bin/mailtrack-compose`, select the saved draft, then paste the generated HTML into its body once. It includes a visible image-load disclosure. Saving the draft again lets subsequent invocations detect the existing pixel. Per-draft state lives privately under `~/Library/Application Support/MailTrack/drafts` and must not be committed.

The helper checks readable MIME parts for a tracking URL, reuses local registration state for unchanged metadata, and serializes concurrent invocations. It does not automatically send mail or fetch the pixel itself. Mail may retrieve the remote image during paste/rendering, before sending; that fetch does not prove recipient reading. Do not disable Apple Mail Privacy Protection to obtain counts.

Draft selection matches saved subjects to open Mail windows; use distinct subjects when composing multiple drafts. The retained UI workflow requires manual draft selection and pasting. It has not been replaced by an unattended sending mechanism.
