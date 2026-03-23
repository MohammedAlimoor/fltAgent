"""Memory/Plan/Conversation persistence service."""

import json
import os
import secrets
import shutil
from datetime import datetime
from pathlib import Path

from fagent.models.schemas import (
    Conversation,
    ConversationIndex,
    ConversationMeta,
    Plan,
    ProjectMemory,
    TokenUsage,
)


class MemoryService:
    """Persists conversation, memory, and plan to .fagent/ directory."""

    def _fagent_path(self, project_dir: str, filename: str) -> str:
        return os.path.join(project_dir, ".fagent", filename)

    def _conv_dir(self, project_dir: str, conv_id: str) -> str:
        return os.path.join(project_dir, ".fagent", "conversations", conv_id)

    def _conv_path(self, project_dir: str, conv_id: str, filename: str) -> str:
        return os.path.join(self._conv_dir(project_dir, conv_id), filename)

    def _read_json(self, path: str) -> dict | list | None:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    def _write_json(self, path: str, data: dict | list) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    # ─── Migration ────────────────────────────────────────────────────────

    def _ensure_migrated(self, project_dir: str) -> None:
        """Lazy migration from single-conversation to multi-conversation layout.

        Only migrates when old-style conversation.json or plan.json exist.
        For brand-new projects (no old files), just creates an empty index.
        """
        index_path = self._fagent_path(project_dir, "conversations.json")
        if os.path.exists(index_path):
            return

        old_conv_path = self._fagent_path(project_dir, "conversation.json")
        old_plan_path = self._fagent_path(project_dir, "plan.json")

        has_old_data = os.path.exists(old_conv_path) or os.path.exists(old_plan_path)

        if not has_old_data:
            # Brand-new project — just create an empty index.
            # create_conversation() will add the first entry.
            index = ConversationIndex()
            self._write_json(index_path, index.model_dump(mode="json"))
            return

        # Migrate old single-conversation layout → multi-conversation
        conv_id = secrets.token_hex(4)
        conv_dir = self._conv_dir(project_dir, conv_id)
        os.makedirs(conv_dir, exist_ok=True)

        now = datetime.now()
        message_count = 0
        title = "Initial Conversation"

        if os.path.exists(old_conv_path):
            old_data = self._read_json(old_conv_path)
            if old_data and isinstance(old_data, dict):
                msgs = old_data.get("messages", [])
                message_count = len(msgs)
                for m in msgs:
                    if m.get("role") == "user" and m.get("content", "").strip():
                        title = m["content"][:60].strip()
                        break
            shutil.move(old_conv_path, os.path.join(conv_dir, "conversation.json"))
        else:
            self._write_json(
                os.path.join(conv_dir, "conversation.json"),
                Conversation().model_dump(mode="json"),
            )

        if os.path.exists(old_plan_path):
            shutil.move(old_plan_path, os.path.join(conv_dir, "plan.json"))
        else:
            self._write_json(
                os.path.join(conv_dir, "plan.json"),
                Plan().model_dump(mode="json"),
            )

        index = ConversationIndex(
            active_conversation_id=conv_id,
            conversations=[
                ConversationMeta(
                    id=conv_id,
                    title=title,
                    created_at=now,
                    updated_at=now,
                    message_count=message_count,
                )
            ],
        )
        self._write_json(index_path, index.model_dump(mode="json"))

    # ─── Conversation Index ───────────────────────────────────────────────

    def load_conversation_index(self, project_dir: str) -> ConversationIndex:
        self._ensure_migrated(project_dir)
        path = self._fagent_path(project_dir, "conversations.json")
        data = self._read_json(path)
        if data:
            return ConversationIndex.model_validate(data)
        return ConversationIndex()

    def save_conversation_index(
        self, project_dir: str, index: ConversationIndex
    ) -> None:
        path = self._fagent_path(project_dir, "conversations.json")
        self._write_json(path, index.model_dump(mode="json"))

    def get_active_conversation_id(self, project_dir: str) -> str:
        index = self.load_conversation_index(project_dir)
        return index.active_conversation_id

    def set_active_conversation_id(
        self, project_dir: str, conv_id: str
    ) -> None:
        index = self.load_conversation_index(project_dir)
        index.active_conversation_id = conv_id
        self.save_conversation_index(project_dir, index)

    def create_conversation(
        self, project_dir: str, title: str = "New Conversation"
    ) -> str:
        """Create a new conversation directory. Returns conv_id."""
        self._ensure_migrated(project_dir)
        conv_id = secrets.token_hex(4)
        conv_dir = self._conv_dir(project_dir, conv_id)
        os.makedirs(conv_dir, exist_ok=True)

        # Initialize empty conversation and plan
        self._write_json(
            os.path.join(conv_dir, "conversation.json"),
            Conversation().model_dump(mode="json"),
        )
        self._write_json(
            os.path.join(conv_dir, "plan.json"),
            Plan().model_dump(mode="json"),
        )

        # Update index
        now = datetime.now()
        index = self.load_conversation_index(project_dir)
        index.conversations.append(
            ConversationMeta(
                id=conv_id,
                title=title,
                created_at=now,
                updated_at=now,
            )
        )
        index.active_conversation_id = conv_id
        self.save_conversation_index(project_dir, index)

        return conv_id

    # ─── Conversation ─────────────────────────────────────────────────────

    def load_conversation(self, project_dir: str, conv_id: str) -> Conversation:
        self._ensure_migrated(project_dir)
        path = self._conv_path(project_dir, conv_id, "conversation.json")
        data = self._read_json(path)
        if data:
            return Conversation.model_validate(data)
        return Conversation()

    def save_conversation(
        self, project_dir: str, conv_id: str, conv: Conversation
    ) -> None:
        self._ensure_migrated(project_dir)
        path = self._conv_path(project_dir, conv_id, "conversation.json")
        self._write_json(path, conv.model_dump(mode="json"))

    # ─── Memory ───────────────────────────────────────────────────────────

    def load_memory(self, project_dir: str) -> ProjectMemory:
        path = self._fagent_path(project_dir, "memory.json")
        data = self._read_json(path)
        if data:
            return ProjectMemory.model_validate(data)
        return ProjectMemory()

    def save_memory(self, project_dir: str, mem: ProjectMemory) -> None:
        path = self._fagent_path(project_dir, "memory.json")
        self._write_json(path, mem.model_dump(mode="json"))

    # ─── Plan ─────────────────────────────────────────────────────────────

    def load_plan(self, project_dir: str, conv_id: str) -> Plan:
        self._ensure_migrated(project_dir)
        path = self._conv_path(project_dir, conv_id, "plan.json")
        data = self._read_json(path)
        if data:
            return Plan.model_validate(data)
        return Plan()

    def save_plan(self, project_dir: str, conv_id: str, plan: Plan) -> None:
        self._ensure_migrated(project_dir)
        path = self._conv_path(project_dir, conv_id, "plan.json")
        self._write_json(path, plan.model_dump(mode="json"))
