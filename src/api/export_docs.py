"""Export docs/openapi.json and docs/postman_collection.json from the FastAPI app:  python -m src.api.export_docs"""

from __future__ import annotations

import json
from pathlib import Path

from src.api.main import app

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = {
    "ticker": "TCS",
    "group_name": "IT Services",
    "sector": "Information Technology",
}


def postman(spec: dict) -> dict:
    """Postman v2.1 collection built from the OpenAPI paths (one GET request per endpoint, folders by tag)."""
    folders: dict[str, list] = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            url_path = path
            for name, val in EXAMPLES.items():
                url_path = url_path.replace("{" + name + "}", val.replace(" ", "%20"))
            query = [
                {
                    "key": p["name"],
                    "value": "",
                    "disabled": True,
                    "description": p.get("description", ""),
                }
                for p in op.get("parameters", [])
                if p["in"] == "query"
            ]
            folders.setdefault(op.get("tags", ["api"])[0], []).append(
                {
                    "name": f"{method.upper()} {path}",
                    "request": {
                        "method": method.upper(),
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}" + url_path,
                            "host": ["{{baseUrl}}"],
                            "path": url_path.strip("/").split("/"),
                            "query": query,
                        },
                        "description": op.get("description") or op.get("summary", ""),
                    },
                }
            )
    return {
        "info": {
            "name": spec["info"]["title"],
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            "description": spec["info"].get("description", ""),
        },
        "variable": [{"key": "baseUrl", "value": "http://localhost:8000"}],
        "item": [{"name": tag, "item": items} for tag, items in folders.items()],
    }


def main() -> None:
    (ROOT / "docs").mkdir(exist_ok=True)
    spec = app.openapi()
    (ROOT / "docs" / "openapi.json").write_text(json.dumps(spec, indent=2))
    (ROOT / "docs" / "postman_collection.json").write_text(
        json.dumps(postman(spec), indent=2)
    )
    n = sum(len(v) for v in spec["paths"].values())
    print(f"openapi.json: {n} endpoints; postman_collection.json written")


if __name__ == "__main__":
    main()
