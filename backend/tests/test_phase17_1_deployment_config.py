"""Phase 17.1: static consistency of the production Compose stack and its deploy workflow.

Phase 17 finding A: ``deploy-production.yml`` ran ``docker compose exec -T db pg_dump`` while
``deploy/docker-compose.prod.yml`` deliberately has no ``db`` service (production uses an external
PostgreSQL through ``DATABASE_URL``). The workflow also passed ``TAG=...`` while the Compose file
requires ``${API_IMAGE}``, and ``bootstrap-host.sh`` installed the file under a name plain
``docker compose`` does not discover.

These checks are static: no Docker daemon, image build or deployment runs here. They pin the
architecture that the repository actually documents, so a future ``db`` service or a renamed file
has to be an explicit, reviewed change rather than a silent workflow break.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PROD_COMPOSE = ROOT / "deploy" / "docker-compose.prod.yml"
LOCAL_COMPOSE = ROOT / "deploy" / "docker-compose.local.yml"
DEV_COMPOSE = ROOT / "backend" / "docker-compose.yml"
PROD_WORKFLOW = ROOT / ".github" / "workflows" / "deploy-production.yml"
STAGING_WORKFLOW = ROOT / ".github" / "workflows" / "deploy-staging.yml"
BOOTSTRAP = ROOT / "deploy" / "bootstrap-host.sh"

# One `docker compose ...` invocation up to the end of the line.
COMPOSE_CALL = re.compile(r"docker compose\b([^\n]*)")
# Tokens whose following value is a flag argument, not a service name.
VALUE_FLAGS = {"-f", "--file", "-p", "--project-name", "--env-file", "--profile", "--ansi", "--progress"}
SUBCOMMANDS = {
    "exec",
    "run",
    "pull",
    "up",
    "down",
    "ps",
    "logs",
    "restart",
    "stop",
    "start",
    "build",
    "config",
}
# Subcommands where every remaining non-flag token is a service name.
MULTI_SERVICE = {"up", "pull", "restart", "stop", "start", "down"}


def _compose_services(path: Path) -> set[str]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return set(document.get("services", {}))


def _referenced_services(workflow: Path) -> set[str]:
    """Service names passed to `docker compose <subcommand>` in a workflow file."""
    text = workflow.read_text(encoding="utf-8")
    found: set[str] = set()
    for match in COMPOSE_CALL.finditer(text):
        tokens = match.group(1).split()
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token in VALUE_FLAGS:
                index += 2
                continue
            if token.startswith("-") or "=" in token:
                index += 1
                continue
            break
        if index >= len(tokens):
            continue
        subcommand = tokens[index]
        if subcommand not in SUBCOMMANDS:
            continue
        rest = [
            token.strip("\"';")
            for token in tokens[index + 1 :]
            if not token.startswith("-") and "=" not in token and token not in {"--services"}
        ]
        rest = [token for token in rest if token]
        if subcommand == "ps" or subcommand == "config":
            continue
        if subcommand in MULTI_SERVICE:
            found.update(rest)
        elif rest:
            # exec/run: the first positional is the service, the rest is the command.
            found.add(rest[0])
    return found


def test_production_compose_has_no_local_database_service() -> None:
    """Pins the documented architecture: PostgreSQL is external to the production stack."""
    services = _compose_services(PROD_COMPOSE)
    assert services == {"api", "web", "edge"}
    assert "db" not in services


def test_local_override_only_overrides_existing_services() -> None:
    prod_services = _compose_services(PROD_COMPOSE)
    override_services = _compose_services(LOCAL_COMPOSE)
    assert override_services <= prod_services, "local override defines a service the stack lacks"


def test_dev_compose_still_owns_its_db_service() -> None:
    services = _compose_services(DEV_COMPOSE)
    assert {"api", "db"} <= services


@pytest.mark.parametrize(
    "workflow",
    [PROD_WORKFLOW, STAGING_WORKFLOW],
    ids=["production", "staging"],
)
def test_workflow_service_references_exist_in_the_repository_stacks(workflow: Path) -> None:
    referenced = _referenced_services(workflow)
    assert "api" in referenced, "workflow no longer manages the api service"
    known = (
        _compose_services(PROD_COMPOSE) | _compose_services(DEV_COMPOSE) | _compose_services(LOCAL_COMPOSE)
    )
    unknown = referenced - known
    assert not unknown, f"{workflow.name} references services that no Compose file defines: {unknown}"


def test_production_workflow_does_not_exec_into_a_database_service() -> None:
    text = PROD_WORKFLOW.read_text(encoding="utf-8")
    assert not re.search(r"docker compose exec\b[^\n]*\bdb\b", text)
    assert "pg_dump" in text, "the pre-migration backup step disappeared"
    # The backup uses the postgres client image against the URL the api container holds.
    assert "postgres:16-alpine" in text
    assert 'docker exec "$cid" printenv DATABASE_URL' in text


def test_production_workflow_supplies_the_image_variable_compose_requires() -> None:
    compose_text = PROD_COMPOSE.read_text(encoding="utf-8")
    assert "${API_IMAGE:?" in compose_text
    workflow_text = PROD_WORKFLOW.read_text(encoding="utf-8")
    assert "API_IMAGE=\"${REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}\"" in workflow_text
    # The old variable never reached Compose; a regression would deploy the previous image.
    assert "TAG=\"${IMAGE_TAG}\" docker compose" not in workflow_text
    # The rollback must set API_IMAGE, not the unused IMAGE variable.
    assert re.search(r"(?<!API_)IMAGE='\$\{previous\}'", workflow_text) is None


def test_host_bootstrap_installs_compose_under_a_discoverable_name() -> None:
    """`docker compose` in /srv/sih26056 only auto-discovers compose.yaml/docker-compose.yml."""
    text = BOOTSTRAP.read_text(encoding="utf-8")
    assert "$APP_DIR/docker-compose.yml" in text
    assert "docker compose --env-file .env.production up -d" in text


def test_dockerfile_defers_client_ip_resolution_to_the_application() -> None:
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "--no-proxy-headers" in dockerfile
    assert "--forwarded-allow-ips" not in dockerfile, (
        "uvicorn proxy handling must not compete with backend/app/core/client_ip.py"
    )
