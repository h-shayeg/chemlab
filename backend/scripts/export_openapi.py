import json
import sys
from pathlib import Path

from app.main import create_app


def export_openapi(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    app = create_app()
    payload = json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"
    output_path.write_text(payload, encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: export_openapi.py <output_path>\n")
        sys.exit(2)
    export_openapi(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
