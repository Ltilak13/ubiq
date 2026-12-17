"""The release workflow's PyPI job: trusted publishing from the checked wheel, inert until the owner opts in."""

import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/release-version.yml").read_text())
TEXT = (ROOT / ".github/workflows/release-version.yml").read_text()


def test_release_publishes_the_built_distribution_after_checks():
    jobs = WORKFLOW["jobs"]
    job = jobs["publish-pypi"]
    assert job["needs"] == "release"
    assert "PYPI_PUBLISH" in job["if"], "the job stays inert until the owner sets the variable"
    assert "needs.release.outputs.published == 'true'" in job["if"]
    assert job["environment"] == "pypi"
    run = "\n".join(step.get("run", "") for step in job["steps"])
    # It uploads the wheel that the release job validated, smoke-tested, and published.
    assert "gh release download" in run and "*.whl" in run
    assert "twine upload" in run
    assert "published" in jobs["release"]["outputs"]


def test_publish_job_uses_trusted_publishing_and_no_token():
    job = WORKFLOW["jobs"]["publish-pypi"]
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    assert "secrets." not in TEXT.split("publish-pypi:", 1)[1]
    assert "PYPI_API_TOKEN" not in TEXT
    # The other job gets no id-token permission.
    assert "id-token" not in (WORKFLOW["jobs"]["release"].get("permissions") or {})
    assert "id-token" not in (WORKFLOW.get("permissions") or {})


def test_the_mint_script_exchanges_the_actions_token_for_a_pypi_token(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("mint_pypi_token", ROOT / "scripts/mint_pypi_token.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []

    def fake(request, timeout=30):
        calls.append((request.full_url, request.get_method(), request.data))

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return json.dumps({"value": "jwt"} if len(calls) == 1 else {"token": "pypi-minted"}).encode()
        return Response()

    monkeypatch.setattr(module.urllib.request, "urlopen", fake)
    env = tmp_path / "env"
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://actions.example/token?x=1")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "bearer")
    monkeypatch.setenv("GITHUB_ENV", str(env))
    assert module.main() == 0
    assert calls[0][0] == "https://actions.example/token?x=1&audience=pypi"
    assert calls[1][0] == "https://pypi.org/_/oidc/mint-token" and json.loads(calls[1][2]) == {"token": "jwt"}
    assert env.read_text() == "TWINE_USERNAME=__token__\nTWINE_PASSWORD=pypi-minted\n"
