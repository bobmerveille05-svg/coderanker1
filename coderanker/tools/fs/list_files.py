"""Outil de listing récursif de l'arborescence projet."""

from __future__ import annotations

from pathlib import Path

from coderanker.tools.base import BaseTool

# Répertoires exclus par défaut (relatifs à project_root)
DEFAULT_EXCLUDE = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    ".tox",
    "dist",
    "build",
    "*.egg-info",
    "project_ai/runs",
    ".planning",
}

MAX_FILES = 2_000


class ListFilesTool(BaseTool):
    name = "list_files"
    description = (
        "List all files in the project directory tree. "
        "Excludes .git, node_modules, __pycache__, and other generated directories. "
        "Returns a tree structure as text and a flat list of relative paths."
    )
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "Subdirectory to list (relative to project root). "
                    "Defaults to '.' (entire project)."
                ),
                "default": ".",
            },
            "max_depth": {
                "type": "integer",
                "description": "Maximum depth to traverse (0 = unlimited). Default 0.",
                "default": 0,
            },
            "include_hidden": {
                "type": "boolean",
                "description": "Include hidden files/dirs (starting with '.'). Default false.",
                "default": False,
            },
        },
    }
    required_params = []

    def execute(
        self,
        path: str = ".",
        max_depth: int = 0,
        include_hidden: bool = False,
        **_,
    ) -> dict:
        root = self._resolve_safe(path)

        if not root.exists():
            raise FileNotFoundError(f"Path not found: {path!r}")
        if not root.is_dir():
            raise NotADirectoryError(f"Not a directory: {path!r}")

        files: list[str] = []
        tree_lines: list[str] = []
        truncated = False

        def _should_exclude(p: Path) -> bool:
            name = p.name
            if not include_hidden and name.startswith("."):
                return True
            # Glob-style exclusions
            for excl in DEFAULT_EXCLUDE:
                if "*" in excl:
                    if p.match(excl):
                        return True
                elif name == excl:
                    return True
            return False

        def _walk(directory: Path, prefix: str, depth: int) -> None:
            nonlocal truncated
            if len(files) >= MAX_FILES:
                truncated = True
                return
            if max_depth > 0 and depth > max_depth:
                return

            try:
                entries = sorted(
                    directory.iterdir(), key=lambda e: (e.is_file(), e.name)
                )
            except PermissionError:
                return

            for i, entry in enumerate(entries):
                if _should_exclude(entry):
                    continue
                if len(files) >= MAX_FILES:
                    truncated = True
                    return

                is_last = i == len(entries) - 1
                connector = "└── " if is_last else "├── "
                extension = "    " if is_last else "│   "

                rel = entry.relative_to(self.project_root)
                tree_lines.append(f"{prefix}{connector}{entry.name}")

                if entry.is_dir():
                    _walk(entry, prefix + extension, depth + 1)
                else:
                    files.append(str(rel).replace("\\", "/"))

        # Add root label
        rel_root = (
            root.relative_to(self.project_root)
            if root != self.project_root
            else Path(".")
        )
        tree_lines.append(str(rel_root).replace("\\", "/") + "/")
        _walk(root, "", 1)

        return {
            "path": path,
            "tree": "\n".join(tree_lines),
            "files": files,
            "count": len(files),
            "truncated": truncated,
        }
