"""Verifies that names, fields, limits and variables of the contract agree across API, agent and web."""

import importlib
import inspect
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from contract_map import AGENT_TYPE_PAIRS, APPS, ENDPOINTS, ENV_VARS  # noqa: E402
from export_contracts import load_app, render  # noqa: E402

import ml.scripts.data_schema as data_schema  # noqa: E402,F401  (ml is a namespace package)
from agent import (
    limits,  # noqa: E402
    ports,  # noqa: E402
)
from tests.agent.fakes import (  # noqa: E402
    FakeAgentService,
    FakeLLMClient,
    FakeToolRunner,
    InMemoryRunRecorder,
)

AGENT_ROUTE_VALUES = {
    "analyze",
    "question",
    "missing_info",
    "out_of_scope",
    "tool_error",
    "fallback",
}


# ---------- helpers ----------


def ts_interface_fields(ts_text: str, name: str) -> set[str] | None:
    match = re.search(rf"export interface {name}\s*\{{(.*?)\n\}}", ts_text, re.S)
    if not match:
        return None
    return set(re.findall(r"^\s*(\w+)\??\s*:", match.group(1), re.M))


def ts_union_values(ts_text: str, name: str) -> set[str] | None:
    match = re.search(rf"export type {name}\s*=\s*(.*?);", ts_text, re.S)
    return set(re.findall(r"'([^']+)'", match.group(1))) if match else None


def ts_number_const(ts_text: str, name: str) -> int | None:
    match = re.search(rf"export const {name}\s*=\s*(\d+)", ts_text)
    return int(match.group(1)) if match else None


def ts_function_body(ts_text: str, name: str) -> str | None:
    match = re.search(rf"export const {name}\s*=(.*?)(?=\nexport |\Z)", ts_text, re.S)
    return match.group(1) if match else None


def field_mismatch(
    py_fields: set[str], ts_fields: set[str] | None, py_name: str, ts_name: str
) -> str | None:
    if ts_fields is None:
        return f"type '{ts_name}' is missing in the web types"
    missing_in_ts = sorted(py_fields - ts_fields)
    missing_in_py = sorted(ts_fields - py_fields)
    if missing_in_ts:
        return f"{py_name}: field(s) {missing_in_ts} missing in web type {ts_name}"
    if missing_in_py:
        return f"{ts_name}: field(s) {missing_in_py} missing in model {py_name}"
    return None


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def model_fields(app: str, name: str) -> set[str] | None:
    module = importlib.import_module(APPS[app].schemas_module)
    model = getattr(module, name, None)
    return set(model.model_fields) if model is not None else None


# ---------- 1. declared rows ----------


@pytest.mark.parametrize("ep", ENDPOINTS, ids=lambda e: f"{e.app}:{e.method} {e.path}")
def test_row_models_and_types_match(ep):
    spec = APPS[ep.app]
    pairs = [(ep.model, ep.web_type), (ep.request_model, ep.web_request_type)]
    for py_name, ts_name in pairs:
        if py_name is None and ts_name is None:
            continue
        py_fields = model_fields(ep.app, py_name)
        assert py_fields is not None, (
            f"model '{py_name}' must exist in {spec.schemas_module}"
        )
        if ts_name is None:
            continue
        if ep.app == "agent":
            ts_fields = ts_interface_fields(read(spec.web_types_file), ts_name)
            problem = field_mismatch(py_fields, ts_fields, py_name, ts_name)
            assert problem is None, problem


@pytest.mark.parametrize("py_name,ts_name", AGENT_TYPE_PAIRS)
def test_agent_shared_types_match(py_name, ts_name):
    py_fields = model_fields("agent", py_name)
    assert py_fields is not None, f"model '{py_name}' must exist in agent.schemas"
    ts_fields = ts_interface_fields(read(APPS["agent"].web_types_file), ts_name)
    assert field_mismatch(py_fields, ts_fields, py_name, ts_name) is None, (
        field_mismatch(py_fields, ts_fields, py_name, ts_name)
    )


def test_agent_route_values_match():
    from agent.schemas import AgentRoute

    assert {r.value for r in AgentRoute} == AGENT_ROUTE_VALUES
    assert (
        ts_union_values(read(APPS["agent"].web_types_file), "AgentRoute")
        == AGENT_ROUTE_VALUES
    )


def test_agent_run_alias_exists():
    assert "export type AgentRun = AgentChatResponse;" in read(
        APPS["agent"].web_types_file
    )


# ---------- 2. implemented rows ----------

IMPLEMENTED = [e for e in ENDPOINTS if e.status == "implemented"]


@pytest.mark.parametrize(
    "ep", IMPLEMENTED, ids=lambda e: f"{e.app}:{e.method} {e.path}"
)
def test_implemented_rows_exist_everywhere(ep):
    spec = APPS[ep.app]
    app = load_app(spec.main_module)
    assert app is not None, (
        f"module {spec.main_module} must exist for an implemented row"
    )
    paths = app.openapi()["paths"]
    assert ep.path in paths and ep.method.lower() in paths[ep.path], (
        f"{ep.method} {ep.path} must exist in OpenAPI of {ep.app}"
    )
    main = importlib.import_module(spec.main_module)
    assert hasattr(main, ep.handler), (
        f"handler '{ep.handler}' must exist in {spec.main_module}"
    )
    if ep.web_function:
        body = ts_function_body(read(spec.web_client_file), ep.web_function)
        assert body is not None, (
            f"web function '{ep.web_function}' must exist in {spec.web_client_file.name}"
        )
        assert f".{ep.method.lower()}" in body, (
            f"'{ep.web_function}' must call method {ep.method}"
        )
        assert f"'{ep.path}'" in body, f"'{ep.web_function}' must call route {ep.path}"


def test_missing_web_function_is_named():
    ts = "export const otherName = async () => { apiClient.post('/agent/chat'); };\n"
    assert ts_function_body(ts, "sendAgentMessage") is None
    assert ts_function_body(ts, "otherName") is not None


def test_missing_field_is_named():
    problem = field_mismatch(
        {"reply", "route", "extra_field"},
        {"reply", "route"},
        "AgentChatResponse",
        "AgentChatResponse",
    )
    assert problem is not None and "extra_field" in problem


# ---------- 3. snapshots ----------


@pytest.mark.parametrize("name", list(APPS))
def test_snapshots_match_live_openapi(name):
    spec = APPS[name]
    app = load_app(spec.main_module)
    if app is None:
        assert not spec.snapshot.exists(), (
            f"snapshot for missing app {name} must not exist"
        )
        return
    assert spec.snapshot.exists(), (
        "snapshot missing: run python scripts/export_contracts.py"
    )
    assert read(spec.snapshot) == render(app), (
        "snapshot differs: run python scripts/export_contracts.py and commit"
    )
    json.loads(read(spec.snapshot))


# ---------- 4. limits ----------


def test_limits_match_web_and_design():
    web = read(APPS["agent"].web_types_file)
    assert ts_number_const(web, "AGENT_MAX_CHARS") == limits.MAX_MESSAGE_CHARS
    assert ts_number_const(web, "AGENT_MAX_HISTORY") == limits.MAX_HISTORY_TURNS
    design = read(ROOT / "apps/web/DESIGN.md")
    chars = {int(n) for n in re.findall(r"n / (\d+)", design)}
    turns = {int(n) for n in re.findall(r"últimos (\d+) turnos", design)}
    assert chars == {limits.MAX_MESSAGE_CHARS}, (
        f"DESIGN.md char limit {chars} differs from MAX_MESSAGE_CHARS"
    )
    assert turns == {limits.MAX_HISTORY_TURNS}, (
        f"DESIGN.md history limit {turns} differs from MAX_HISTORY_TURNS"
    )


def test_other_limits_values():
    assert (limits.MAX_TOOL_CALLS, limits.TOOL_TIMEOUT_S, limits.LLM_TIMEOUT_S) == (
        2,
        5,
        20,
    )


# ---------- 5. environment variables ----------


def used_env_vars() -> set[str]:
    used: set[str] = set()
    config = ROOT / "apps/agent/config.py"
    if config.exists():
        text = read(config)
        used |= set(
            re.findall(
                r"""(?:getenv|environ\.get|environ\[)\(?\s*["'](\w+)["']""", text
            )
        )
    for path in (ROOT / "apps/web/src").rglob("*.ts*"):
        used |= set(re.findall(r"import\.meta\.env\.(VITE_\w+)", read(path)))
    used |= set(
        re.findall(r"^ARG (VITE_\w+)", read(ROOT / "apps/web/Dockerfile"), re.M)
    )
    return used


def test_env_vars_in_compose():
    compose = read(ROOT / "docker-compose.yml")
    missing = [v for v in sorted(set(ENV_VARS) | used_env_vars()) if v not in compose]
    assert not missing, f"variables missing in docker-compose.yml: {missing}"


def test_env_vars_in_env_example():
    env_example = read(ROOT / ".env.example")
    missing = [
        v
        for v in sorted(set(ENV_VARS) | used_env_vars())
        if not re.search(rf"^{v}=", env_example, re.M)
    ]
    assert not missing, f"variables missing in .env.example: {missing}"


def test_env_vars_in_readme():
    readme = read(ROOT / "README.md")
    missing = [v for v in sorted(set(ENV_VARS)) if v not in readme]
    assert not missing, f"variables missing in README.md: {missing}"


# ---------- 6. data contract ----------


def test_data_schema_columns():
    assert data_schema.COLUMNS == [
        "id",
        "text",
        "label",
        "category",
        "source",
        "origin",
        "country",
        "group_key",
        "split",
    ]
    assert data_schema.LABELS == ["ham", "spam"]
    assert data_schema.ORIGINS == ["real", "synthetic"]
    assert data_schema.SPLITS == ["train", "test", "challenge_dev", "challenge_final"]


# ---------- ports and fakes ----------

PORT_FAKES = [
    (ports.LLMClient, FakeLLMClient(["x"]), "complete"),
    (ports.ToolRunner, FakeToolRunner(), "run"),
    (ports.RunRecorder, InMemoryRunRecorder(), "record"),
    (ports.AgentService, FakeAgentService(), "handle"),
]


@pytest.mark.parametrize(
    "protocol,fake,method",
    PORT_FAKES,
    ids=lambda v: getattr(v, "__name__", None) or type(v).__name__,
)
def test_fakes_satisfy_protocol_signature(protocol, fake, method):
    assert isinstance(fake, protocol)
    expected = list(inspect.signature(getattr(protocol, method)).parameters)
    actual = list(inspect.signature(getattr(fake, method)).parameters)
    assert actual == expected[1:], (
        f"{type(fake).__name__}.{method} params {actual} differ from port {expected[1:]}"
    )


def test_agent_env_keys_are_registered_in_contract_map():
    from agent.config import ALLOWED_ENV_KEYS

    missing = sorted(set(ALLOWED_ENV_KEYS) - set(ENV_VARS))
    assert not missing, f"agent variables missing in contract_map.ENV_VARS: {missing}"
