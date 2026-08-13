# Security Policy

## Supported versions

The Volleyball Strategy Advisor is a deterministic, offline-first tactical
analysis skill with **zero hard runtime dependencies** (stdlib only). Security
review should focus on the optional integrations and configuration handling.

| Version | Supported |
|---|---|
| 1.1.x | Yes |
| < 1.1 | No |

## Attack surface

- **No network listeners.** The skill is a library/CLI; it does not open ports.
- **Optional LLM integration.** The LLM router/eval adapter
  (`tools/llm_adapter.py`) only activates when `VOLLEYBALL_USE_LLM_ROUTER=1` (or
  `VOLLEYBALL_USE_LLM_EVAL=1`) **and** `OPENAI_API_KEY` are set. It makes
  outbound HTTPS calls to the configured LLM provider and sends the user's
  request + (for eval) a compact skill output. Do not enable it for sensitive
  prompts. API keys are read from the environment, never logged.
- **File logging.** Optional file logging (`VOLLEYBALL_LOG_FILE` /
  `VOLLEYBALL_FILE_LOGGING`) writes request content to disk. In multi-tenant
  deployments, scope the log directory permissions accordingly.
- **Local config.** `config/local.yaml` and `.env` are gitignored secrets/overrides;
  never commit them.

## Reporting a vulnerability

Please open a private security advisory (or an issue marked `security`) with:
- a clear description and reproducible steps,
- the relevant configuration (with secrets redacted),
- the affected version.

We aim to acknowledge within 72 hours and publish a fix advisory with a
patched release. Do not disclose unpatched vulnerabilities publicly before a fix
is available.

## Hardening recommendations for deployers

- Run the container as the provided non-root user (the `Dockerfile` already does).
- Do not set `OPENAI_API_KEY` unless you intend to use the LLM features.
- Mount `.logs/` on a permission-restricted volume if file logging is enabled.
- Prefer environment-variable config over committed `local.yaml`.