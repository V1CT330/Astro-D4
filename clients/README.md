# Astro-D4 Clients

The web and desktop clients are separate user interfaces over the same Astro-D4 API.

## Web application

Build as a responsive web client. It should provide:
- Sign-in and API session management.
- Task submission and live status polling.
- Task history and result viewer.
- Clear permission prompts for actions that need human approval.
- Usage and account settings.

Never store the server Anthropic key in browser code. Use a server-side session or short-lived user token exchange rather than exposing a shared service key.

## Desktop software

Build as an installed desktop client after the API contract stabilizes. Electron or Tauri are viable shells; choose only after deciding supported operating systems and local automation requirements.

The desktop client should:
- Reuse the web product's API contract.
- Store user credentials in the operating system's secure credential store.
- Request explicit permission before local file or computer access.
- Keep local automation isolated from server-side browser sessions.

No production web or desktop UI is included in this foundation milestone.
