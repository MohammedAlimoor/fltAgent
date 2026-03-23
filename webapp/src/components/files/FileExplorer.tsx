"use client";

import { useState } from "react";
import { FileNode } from "@/lib/types";

interface Props {
  files: FileNode[];
  onFileClick: (path: string) => void;
  activePath?: string;
}

const FILE_ICONS: Record<string, string> = {
  dart: "{}",
  yaml: "Y",
  yml: "Y",
  json: "{ }",
  md: "M",
  ts: "TS",
  tsx: "TS",
  js: "JS",
  jsx: "JS",
  html: "<>",
  css: "#",
  xml: "<>",
  gradle: "G",
  kt: "K",
  swift: "S",
  lock: "L",
  toml: "T",
  properties: "P",
};

function getFileIcon(name: string) {
  const ext = name.split(".").pop()?.toLowerCase() || "";
  return FILE_ICONS[ext] || "F";
}

export default function FileExplorer({ files, onFileClick, activePath }: Props) {
  if (!files || files.length === 0) {
    return (
      <div className="p-4 text-[13px] text-[var(--text-secondary)]">
        No files yet
      </div>
    );
  }

  return (
    <div className="py-1 select-none">
      {files.map((node) => (
        <FileTreeNode
          key={node.path}
          node={node}
          depth={0}
          onFileClick={onFileClick}
          activePath={activePath}
        />
      ))}
    </div>
  );
}

function FileTreeNode({
  node,
  depth,
  onFileClick,
  activePath,
}: {
  node: FileNode;
  depth: number;
  onFileClick: (path: string) => void;
  activePath?: string;
}) {
  const [collapsed, setCollapsed] = useState(true);
  const isActive = node.path === activePath;
  const paddingLeft = 16 + depth * 16;

  if (node.is_dir) {
    return (
      <div>
        <div
          onClick={() => setCollapsed(!collapsed)}
          className="flex items-center h-[22px] cursor-pointer hover:bg-[var(--bg-hover)] text-[13px]"
          style={{ paddingLeft }}
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 16 16"
            className={`shrink-0 mr-1 text-[var(--text-secondary)] transition-transform duration-100 ${collapsed ? "" : "rotate-90"}`}
          >
            <path fill="currentColor" d="M6 4l4 4-4 4z" />
          </svg>
          <span className="text-[var(--text-primary)] truncate">{node.name}</span>
        </div>
        {!collapsed &&
          node.children?.map((child) => (
            <FileTreeNode
              key={child.path}
              node={child}
              depth={depth + 1}
              onFileClick={onFileClick}
              activePath={activePath}
            />
          ))}
      </div>
    );
  }

  return (
    <div
      onClick={() => onFileClick(node.path)}
      className={`flex items-center h-[22px] cursor-pointer text-[13px] ${
        isActive
          ? "bg-[var(--accent-subtle)] text-[var(--text-active)]"
          : "text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
      }`}
      style={{ paddingLeft: paddingLeft + 16 }}
    >
      <span className="w-5 shrink-0 text-[10px] text-[var(--text-secondary)] font-mono text-center mr-1">
        {getFileIcon(node.name)}
      </span>
      <span className="truncate">{node.name}</span>
    </div>
  );
}
