import json
from pathlib import Path

from insightpilot.main import create_app


def main() -> None:
    target = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
    content = json.dumps(
        create_app().openapi(), ensure_ascii=False, indent=2, sort_keys=True
    )
    target.write_text(content + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
