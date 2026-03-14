"""Tests pour coderanker.core.artifacts — ArtifactStore."""

from __future__ import annotations

import json
import pytest
from pathlib import Path

from coderanker.core.artifacts import ArtifactStore
from coderanker.core.errors import ArtifactNotFoundError


class TestArtifactStore:
    def _store(self, ai_dir: Path) -> ArtifactStore:
        return ArtifactStore(ai_dir)

    def _valid_brief(self) -> dict:
        return {
            "title": "My brief",
            "objective": "Build something",
            "success_criteria": ["Done"],
        }

    # ── save / load ──────────────────────────────────────────────────

    def test_save_and_load(self, ai_dir: Path):
        store = self._store(ai_dir)
        data = self._valid_brief()
        store.save("brief.json", data)
        loaded = store.load("brief.json")
        assert loaded["title"] == "My brief"

    def test_save_injects_meta(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("brief.json", self._valid_brief())
        loaded = store.load("brief.json")
        assert "_meta" in loaded
        assert "checksum" in loaded["_meta"]
        assert "saved_at" in loaded["_meta"]

    def test_save_invalid_data_emits_warning(self, ai_dir: Path):
        store = self._store(ai_dir)
        with pytest.warns(UserWarning, match="does not match schema"):
            store.save("brief.json", {"x": 1})

    def test_save_creates_backup(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("state.json", {"version": 1})
        store.save("state.json", {"version": 2})
        backups = store.get_history("state.json")
        assert len(backups) >= 1

    def test_save_no_backup_option(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("state.json", {"version": 1})
        store.save("state.json", {"version": 2}, backup=False)
        backups = store.get_history("state.json")
        assert len(backups) == 0

    def test_load_missing_raises(self, ai_dir: Path):
        store = self._store(ai_dir)
        with pytest.raises(ArtifactNotFoundError):
            store.load("missing.json")

    def test_load_optional_returns_none(self, ai_dir: Path):
        store = self._store(ai_dir)
        result = store.load_optional("missing.json")
        assert result is None

    # ── exists ───────────────────────────────────────────────────────

    def test_exists_true(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("plan.json", {"tasks": [], "execution_order": []})
        assert store.exists("plan.json") is True

    def test_exists_false(self, ai_dir: Path):
        store = self._store(ai_dir)
        assert store.exists("nonexistent.json") is False

    # ── list_all ─────────────────────────────────────────────────────

    def test_list_all_empty(self, ai_dir: Path):
        store = self._store(ai_dir)
        assert store.list_all() == []

    def test_list_all_sorted(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("plan.json", {"tasks": [], "execution_order": []})
        store.save("brief.json", self._valid_brief())
        store.save("design.json", {"architecture": {}})
        names = store.list_all()
        assert names == sorted(names)
        assert "brief.json" in names
        assert "plan.json" in names

    # ── atomic write ─────────────────────────────────────────────────

    def test_no_tmp_file_after_save(self, ai_dir: Path):
        store = self._store(ai_dir)
        store.save("brief.json", self._valid_brief())
        tmp = ai_dir / "artifacts" / "brief.tmp"
        assert not tmp.exists()
