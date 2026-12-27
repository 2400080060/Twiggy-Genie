# Remaining setup blockers

- No deployment blocker remains. The live production app is https://twiggy-genie-phi-rust.vercel.app and Neon is connected.
- The Vercel plugin installer cannot inspect Codex plugins. The documented standalone skills fallback was blocked by critical security audit findings, and no audit bypass was used.
- The Vercel-wide smoke script's external Host spoof case receives 404 at the Vercel ingress; invalid Bearer requests on the actual public app domain correctly receive 401. This does not block ordinary app routes.
- Production `GROQ_API_KEY` is configured as a Vercel Secret. The local API key file stays untracked.
- Earlier full Groq evaluation was rate-limited; see `EVALS.md`.
