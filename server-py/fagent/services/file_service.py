"""File operations service with path traversal protection."""

import os
import re
from pathlib import Path

from fagent.models.schemas import FileNode, SearchResult


class FileService:
    """Handles all file operations with safety checks."""

    def safe_path(self, base_dir: str, rel_path: str) -> str:
        """Ensure the path stays within base_dir (prevent path traversal)."""
        abs_path = os.path.abspath(os.path.join(base_dir, rel_path))
        base_abs = os.path.abspath(base_dir)
        if not abs_path.startswith(base_abs):
            raise ValueError(f"path traversal denied: {rel_path}")
        return abs_path

    def create_file(self, base_dir: str, rel_path: str, content: str) -> None:
        abs_path = self.safe_path(base_dir, rel_path)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        with open(abs_path, "w", encoding="utf-8") as f:
            f.write(content)

    def read_file(self, base_dir: str, rel_path: str) -> str:
        abs_path = self.safe_path(base_dir, rel_path)
        with open(abs_path, "r", encoding="utf-8") as f:
            return f.read()

    def _normalize_whitespace(self, text: str) -> str:
        """Normalize whitespace for fuzzy matching: collapse runs of spaces/tabs,
        normalize line endings, and strip trailing whitespace per line."""
        lines = text.replace("\r\n", "\n").split("\n")
        normalized = []
        for line in lines:
            # Preserve leading indent structure but normalize spaces vs tabs
            stripped = line.rstrip()
            normalized.append(stripped)
        return "\n".join(normalized)

    def _find_best_match(self, content: str, old_str: str) -> str | None:
        """Try to find the actual text in the file that matches old_str
        after whitespace normalization. Returns the original text if found."""
        norm_old = self._normalize_whitespace(old_str)
        norm_content = self._normalize_whitespace(content)

        if norm_old in norm_content:
            # Find the position in normalized content
            start = norm_content.index(norm_old)
            end = start + len(norm_old)

            # Map back to original content by counting newlines
            norm_lines = norm_content[:start].count("\n")
            orig_lines = content.split("\n")

            # Count characters to find start position in original
            orig_start = 0
            for i in range(norm_lines):
                orig_start += len(orig_lines[i]) + 1  # +1 for \n

            # Adjust for position within the line
            norm_line_start = norm_content.rfind("\n", 0, start) + 1
            char_offset_in_norm = start - norm_line_start

            # Find matching position in original line
            orig_line = orig_lines[norm_lines]
            orig_stripped = orig_line.rstrip()
            if char_offset_in_norm <= len(orig_stripped):
                orig_start += char_offset_in_norm

            # Count how many original lines the match spans
            match_newlines = norm_old.count("\n")
            orig_end = orig_start
            lines_counted = 0
            for i in range(orig_start, len(content)):
                if lines_counted >= match_newlines:
                    # Find end of last matched line content
                    remaining_norm = norm_old.split("\n")[-1]
                    line_idx = norm_lines + match_newlines
                    if line_idx < len(orig_lines):
                        orig_last_line = orig_lines[line_idx].rstrip()
                        orig_end = orig_start
                        for j in range(norm_lines, line_idx):
                            orig_end += len(orig_lines[j]) + 1
                        orig_end += len(remaining_norm)
                    break
                if content[i] == "\n":
                    lines_counted += 1

            # Simpler approach: reconstruct from line mapping
            old_lines = norm_old.split("\n")
            orig_matched_lines = orig_lines[norm_lines : norm_lines + len(old_lines)]
            if len(orig_matched_lines) == len(old_lines):
                candidate = "\n".join(orig_matched_lines)
                if self._normalize_whitespace(candidate) == norm_old:
                    return candidate

        return None

    def edit_file(
        self, base_dir: str, rel_path: str, old_str: str, new_str: str
    ) -> None:
        content = self.read_file(base_dir, rel_path)

        # 1. Try exact match first
        if old_str in content:
            new_content = content.replace(old_str, new_str, 1)
            self.create_file(base_dir, rel_path, new_content)
            return

        # 2. Try whitespace-normalized match
        actual_text = self._find_best_match(content, old_str)
        if actual_text and actual_text in content:
            new_content = content.replace(actual_text, new_str, 1)
            self.create_file(base_dir, rel_path, new_content)
            return

        # 3. Fail with helpful context
        # Show lines around potential matches to help the AI correct itself
        lines = content.split("\n")
        # Find lines that contain any significant word from old_str
        old_words = set(
            w for w in re.split(r'\W+', old_str) if len(w) > 3
        )
        hint_lines: list[str] = []
        if old_words:
            for i, line in enumerate(lines):
                if any(w in line for w in old_words):
                    # Show context: 1 line before and after
                    start = max(0, i - 1)
                    end = min(len(lines), i + 2)
                    for j in range(start, end):
                        marker = ">>>" if j == i else "   "
                        hint_lines.append(f"{marker} L{j+1}: {lines[j]}")
                    hint_lines.append("   ---")
                    if len(hint_lines) > 30:  # Don't flood
                        break

        error_msg = f"old_string not found in {rel_path}."
        if hint_lines:
            error_msg += (
                " Similar lines found:\n" + "\n".join(hint_lines)
                + "\nTip: Use read_file to get the exact current content before editing."
            )
        else:
            error_msg += (
                " The file content may have changed."
                " Use read_file to get the current content before retrying."
            )
        raise ValueError(error_msg)

    def delete_file(self, base_dir: str, rel_path: str) -> None:
        abs_path = self.safe_path(base_dir, rel_path)
        os.remove(abs_path)

    def list_files(self, base_dir: str, rel_path: str = "") -> list[FileNode]:
        root = base_dir
        if rel_path:
            root = self.safe_path(base_dir, rel_path)
        return self._build_tree(root, base_dir)

    def search_files(
        self, base_dir: str, pattern: str, rel_path: str = ""
    ) -> list[SearchResult]:
        root = base_dir
        if rel_path:
            root = self.safe_path(base_dir, rel_path)

        results: list[SearchResult] = []
        for dirpath, _, filenames in os.walk(root):
            for filename in filenames:
                if filename.startswith("."):
                    continue
                file_path = os.path.join(dirpath, filename)
                if os.path.getsize(file_path) > 1 << 20:  # 1MB limit
                    continue
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        lines = f.readlines()
                    for i, line in enumerate(lines):
                        if pattern in line:
                            rel = os.path.relpath(file_path, base_dir)
                            results.append(
                                SearchResult(
                                    file=rel,
                                    line=i + 1,
                                    text=line.strip(),
                                )
                            )
                except (OSError, UnicodeDecodeError):
                    continue
        return results

    def _build_tree(self, dir_path: str, base_dir: str) -> list[FileNode]:
        nodes: list[FileNode] = []
        try:
            entries = sorted(os.listdir(dir_path))
        except OSError:
            return nodes

        for name in entries:
            if name.startswith("."):
                continue
            abs_path = os.path.join(dir_path, name)
            rel_path = os.path.relpath(abs_path, base_dir)
            is_dir = os.path.isdir(abs_path)

            node = FileNode(name=name, path=rel_path, is_dir=is_dir)
            if is_dir:
                node.children = self._build_tree(abs_path, base_dir)
            nodes.append(node)
        return nodes
