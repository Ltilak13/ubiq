"""Exchange the workflow's OIDC identity for a short-lived PyPI upload token (trusted publishing).

Run in a job with `id-token: write`. Writes `TWINE_USERNAME` and `TWINE_PASSWORD` to `$GITHUB_ENV`
for `twine upload`. PyPI accepts the exchange only from the workflow that the project owner
registered as a trusted publisher, so no long-lived token exists.
"""

import json
import os
import sys
import urllib.request

MINT = "https://pypi.org/_/oidc/mint-token"


def _json(request: urllib.request.Request) -> dict:
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https URLs
        return json.loads(response.read())


def main() -> int:
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=pypi"
    request = urllib.request.Request(url, headers={"Authorization": "bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    identity = _json(request)["value"]
    print(f"::add-mask::{identity}")
    mint = urllib.request.Request(MINT, data=json.dumps({"token": identity}).encode(),
                                  headers={"Content-Type": "application/json"}, method="POST")
    token = _json(mint)["token"]
    print(f"::add-mask::{token}")
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
        env.write(f"TWINE_USERNAME=__token__\nTWINE_PASSWORD={token}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
