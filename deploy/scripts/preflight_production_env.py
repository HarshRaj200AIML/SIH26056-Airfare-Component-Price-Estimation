#!/usr/bin/env python3
"""Pre-deployment check of a production environment file for the SIH26056 API.

Phase 17 addition. The application itself already refuses to start in production without
``API_KEY`` (``Settings._require_api_key_in_production``); this script catches the *other*
misconfigurations before a container is rolled out, and it can run on a build agent that has no
database access.

    python deploy/scripts/preflight_production_env.py --env-file deploy/.env.production

Rules:
  * only variable NAMES and verdicts are printed — never a value, so a failed check is safe to
    paste into an issue;
  * the accepted names are exactly the settings the application reads (see
    ``backend/app/core/config.py``) plus the two Compose-level names ``APP_DOMAIN``/``API_IMAGE``;
  * an unknown name is a warning, not a failure: ``Settings`` ignores extra keys (``extra="ignore"``),
    so a typo would otherwise be silently ignored;
  * exit status 1 when any check fails, 0 otherwise.

This script validates configuration only. It does not prove the database is reachable, that TLS
works, or that images were built.
"""

from __future__ import annotations

import argparse
import ipaddress
import re
import sys
from pathlib import Path

# Every environment name backend/app/core/config.py actually reads, plus Compose-only names.
KNOWN = {
    "APP_NAME", "APP_VERSION", "API_V1_PREFIX", "ENVIRONMENT", "LOG_LEVEL", "LOG_JSON",
    "MODEL_DIR", "REPORTS_DIR", "EXPECTED_MODEL_VERSION", "EXPLANATION_CACHE_SIZE",
    "REFERENCE_DATASET_PATH", "DATABASE_URL", "PERSISTENCE_ENABLED", "DB_ECHO",
    "DB_POOL_PRE_PING", "DB_CONNECT_TIMEOUT", "CORS_ORIGINS", "API_KEY",
    "RATE_LIMIT_PER_MINUTE", "MAX_REQUEST_BYTES", "EXPOSE_API_DOCS", "TRUSTED_PROXY_IPS",
    "ALERTS_SCHEDULER_ENABLED",
    "ALERTS_POLL_SECONDS", "ALERTS_MAX_PER_CYCLE", "ALERTS_MAX_FAILURES",
    "ALERT_DEFAULT_COOLDOWN_MINUTES", "ALERT_EMAIL_ENABLED", "ALERT_EMAIL_FROM",
    # Compose-level (not read by the Python process):
    "APP_DOMAIN", "API_IMAGE",
}

WEAK_API_KEYS = {
    "change-me", "changeme", "test", "secret", "password", "api-key", "apikey",
    "your-api-key", "replace-me", "example", "development",
}

LINE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = LINE.match(raw)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


class Report:
    def __init__(self) -> None:
        self.failures = 0
        self.warnings = 0

    def ok(self, name: str, detail: str) -> None:
        print(f"PASS  {name:<26} {detail}")

    def fail(self, name: str, detail: str) -> None:
        self.failures += 1
        print(f"FAIL  {name:<26} {detail}")

    def warn(self, name: str, detail: str) -> None:
        self.warnings += 1
        print(f"WARN  {name:<26} {detail}")


def check(env: dict[str, str], report: Report, allow_localhost: bool) -> None:
    environment = env.get("ENVIRONMENT", "").strip().lower()
    if environment in {"production", "prod"}:
        report.ok("ENVIRONMENT", "production")
    else:
        report.fail("ENVIRONMENT", f"expected 'production', found {environment or 'unset'!r}")

    api_key = env.get("API_KEY", "")
    if not api_key.strip():
        report.fail("API_KEY", "unset — production refuses to start and history would be public")
    elif len(api_key) < 32:
        report.fail("API_KEY", f"only {len(api_key)} characters; use at least 32 (openssl rand -hex 32)")
    elif api_key.strip().lower() in WEAK_API_KEYS:
        report.fail("API_KEY", "placeholder value; generate a random key")
    elif len(set(api_key)) < 8:
        report.fail("API_KEY", "too few distinct characters; generate a random key")
    else:
        report.ok("API_KEY", f"present, {len(api_key)} characters")

    database_url = env.get("DATABASE_URL", "").strip()
    lowered = database_url.lower()
    if not database_url:
        report.fail("DATABASE_URL", "unset")
    elif lowered.startswith("sqlite"):
        report.fail("DATABASE_URL", "SQLite in production: no server-side concurrency or backups")
    elif not lowered.startswith(("postgresql+psycopg2://", "postgresql://")):
        report.fail("DATABASE_URL", "expected a postgresql+psycopg2:// URL")
    elif "sslmode=" not in lowered:
        report.warn("DATABASE_URL", "no sslmode=require; managed databases usually enforce TLS")
    else:
        report.ok("DATABASE_URL", "postgresql URL with explicit sslmode")

    persistence = env.get("PERSISTENCE_ENABLED", "true").strip().lower()
    if persistence in {"true", "1", "yes", "on"}:
        report.ok("PERSISTENCE_ENABLED", "enabled")
    else:
        report.fail("PERSISTENCE_ENABLED", "disabled — history, alerts and advice lose persistence")

    origins = [o.strip() for o in env.get("CORS_ORIGINS", "").split(",") if o.strip()]
    if not origins:
        report.ok("CORS_ORIGINS", "empty — same-origin deployment, no cross-origin browser access")
    elif any(o == "*" for o in origins):
        report.fail("CORS_ORIGINS", "wildcard origin with a credentialed API is not acceptable")
    elif any(o.startswith("http://") for o in origins):
        report.fail("CORS_ORIGINS", "plain-HTTP origin in production")
    elif not allow_localhost and any("localhost" in o or "127.0.0.1" in o for o in origins):
        report.warn("CORS_ORIGINS", "loopback origin; expected for a local run, not for a public host")
    else:
        report.ok("CORS_ORIGINS", f"{len(origins)} origin(s), https only")

    proxies = [entry.strip() for entry in env.get("TRUSTED_PROXY_IPS", "").split(",") if entry.strip()]
    if not proxies:
        report.warn(
            "TRUSTED_PROXY_IPS",
            "unset - behind the edge/web proxies every client shares one rate-limit bucket",
        )
    elif any(entry in {"*", "0.0.0.0/0", "::/0"} for entry in proxies):
        report.fail(
            "TRUSTED_PROXY_IPS",
            "wildcard: X-Forwarded-For would be client-controlled and rate limiting spoofable",
        )
    else:
        invalid = []
        for entry in proxies:
            try:
                ipaddress.ip_network(entry, strict=False)
            except ValueError:
                invalid.append(entry)
        if invalid:
            report.fail("TRUSTED_PROXY_IPS", f"not an IP/CIDR: {', '.join(invalid)}")
        else:
            report.ok(
                "TRUSTED_PROXY_IPS", f"{len(proxies)} proxy network(s) may set X-Forwarded-For"
            )

    try:
        limit = int(env.get("RATE_LIMIT_PER_MINUTE", "120"))
        if limit == 0:
            report.warn("RATE_LIMIT_PER_MINUTE", "0 disables rate limiting")
        elif limit < 10:
            report.fail("RATE_LIMIT_PER_MINUTE", f"{limit}/min is too low for real use")
        elif limit > 6000:
            report.warn("RATE_LIMIT_PER_MINUTE", f"{limit}/min is effectively no limit")
        else:
            report.ok("RATE_LIMIT_PER_MINUTE", str(limit))
    except ValueError:
        report.fail("RATE_LIMIT_PER_MINUTE", "not an integer")

    try:
        body = int(env.get("MAX_REQUEST_BYTES", "32768"))
        if body < 1024 or body > 1_048_576:
            report.fail("MAX_REQUEST_BYTES", f"{body} outside 1024..1048576")
        else:
            report.ok("MAX_REQUEST_BYTES", str(body))
    except ValueError:
        report.fail("MAX_REQUEST_BYTES", "not an integer")

    log_level = env.get("LOG_LEVEL", "INFO").strip().upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        report.fail("LOG_LEVEL", f"{log_level!r} is not a logging level")
    elif log_level == "DEBUG":
        report.warn("LOG_LEVEL", "DEBUG in production is noisy; use INFO")
    else:
        report.ok("LOG_LEVEL", log_level)

    log_json = env.get("LOG_JSON", "").strip().lower()
    if log_json in {"true", "1", "yes", "on"}:
        report.ok("LOG_JSON", "true — one JSON object per line")
    else:
        report.warn("LOG_JSON", "false; set true so the container log stream is parseable")

    version = env.get("EXPECTED_MODEL_VERSION", "").strip()
    if version:
        report.ok("EXPECTED_MODEL_VERSION", "set (mismatch degrades /health and /ready)")
    else:
        report.warn("EXPECTED_MODEL_VERSION", "unset — a swapped model would not be detected")

    email_enabled = env.get("ALERT_EMAIL_ENABLED", "false").strip().lower()
    if email_enabled in {"true", "1", "yes", "on"} and not env.get("ALERT_EMAIL_FROM", "").strip():
        report.fail("ALERT_EMAIL_FROM", "email delivery enabled without a sender address")
    elif email_enabled in {"true", "1", "yes", "on"}:
        report.warn("ALERT_EMAIL_FROM", "email enabled; SMTP delivery is NOT implemented/tested in Phase 17")
    else:
        report.ok("ALERT_EMAIL_ENABLED", "false — in-app notifications only")

    unknown = sorted(set(env) - KNOWN)
    for name in unknown:
        report.warn(name, "not read by the application (Settings ignores unknown keys)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument(
        "--allow-localhost",
        action="store_true",
        help="treat loopback CORS origins as expected (local production-mode run)",
    )
    args = parser.parse_args(argv)

    if not args.env_file.is_file():
        print(f"FAIL  env file not found: {args.env_file}", file=sys.stderr)
        return 1

    env = read_env_file(args.env_file)
    print(f"preflight: {args.env_file} ({len(env)} setting(s), values never printed)")
    report = Report()
    check(env, report, args.allow_localhost)
    print(
        f"preflight: {report.failures} failure(s), {report.warnings} warning(s) — "
        + ("NOT ready to deploy" if report.failures else "configuration checks passed")
    )
    return 1 if report.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
