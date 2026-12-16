"""Versioned prompt files (`prompts/<agent>.v<N>.md`), read once at startup by the container."""

from pathlib import Path

from pagerless.core.errors import NotFound
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.llm import Prompt


class FilePromptRepository:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def get(self, prompt_id: str) -> Result[Prompt]:
        path = self._directory / f"{prompt_id}.md"
        if not path.is_file():
            return Err(NotFound(message=f"prompt file {path} does not exist"))
        return Ok(Prompt(id=prompt_id, text=path.read_text(encoding="utf-8")))
