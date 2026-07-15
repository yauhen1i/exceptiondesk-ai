import json

from .config import get_settings
from .repository import Repository
from .workflow import WorkflowEngine


def main() -> int:
    settings = get_settings()
    result = WorkflowEngine(Repository(settings.database_file), settings).evaluate()
    print(json.dumps(result.model_dump(), indent=2))
    return 0 if result.pass_rate == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
