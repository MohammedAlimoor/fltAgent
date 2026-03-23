import { create } from "zustand";
import { Project, FileNode } from "@/lib/types";
import * as api from "@/lib/api";

export interface OpenTab {
  path: string;
  content: string;
  dirty: boolean;
}

interface ProjectState {
  projects: Project[];
  currentProject: Project | null;
  files: FileNode[];
  // Multi-tab support
  openTabs: OpenTab[];
  activeTabPath: string | null;
  activeFile: { path: string; content: string } | null;

  loadProjects: () => Promise<void>;
  createProject: (name: string, idea: string) => Promise<Project>;
  setCurrentProject: (project: Project) => void;
  deleteProject: (id: string) => Promise<void>;
  loadFiles: (projectId: string) => Promise<void>;
  openFile: (projectId: string, path: string) => Promise<void>;
  saveFile: (projectId: string, path: string, content: string) => Promise<void>;
  closeTab: (path: string) => void;
  setActiveTab: (path: string) => void;
  updateTabContent: (path: string, content: string) => void;
  closeFile: () => void;
}

function getActiveFile(openTabs: OpenTab[], activeTabPath: string | null) {
  if (!activeTabPath) return null;
  const tab = openTabs.find((t) => t.path === activeTabPath);
  return tab ? { path: tab.path, content: tab.content } : null;
}

export const useProjectStore = create<ProjectState>((set, get) => ({
  projects: [],
  currentProject: null,
  files: [],
  openTabs: [],
  activeTabPath: null,
  activeFile: null,

  loadProjects: async () => {
    const projects = await api.listProjects();
    set({ projects: projects || [] });
  },

  createProject: async (name, idea) => {
    const project = await api.createProject(name, idea);
    set((s) => ({ projects: [...s.projects, project] }));
    return project;
  },

  setCurrentProject: (project) => {
    set({ currentProject: project, files: [], openTabs: [], activeTabPath: null, activeFile: null });
  },

  deleteProject: async (id) => {
    await api.deleteProject(id);
    set((s) => ({
      projects: s.projects.filter((p) => p.id !== id),
      currentProject: s.currentProject?.id === id ? null : s.currentProject,
    }));
  },

  loadFiles: async (projectId) => {
    const files = await api.listFiles(projectId);
    set({ files: files || [] });
  },

  openFile: async (projectId, path) => {
    const { openTabs } = get();
    const existing = openTabs.find((t) => t.path === path);
    if (existing) {
      set({ activeTabPath: path, activeFile: { path: existing.path, content: existing.content } });
      return;
    }
    const file = await api.readFile(projectId, path);
    const newTabs = [...openTabs, { path: file.path, content: file.content, dirty: false }];
    set({
      openTabs: newTabs,
      activeTabPath: file.path,
      activeFile: { path: file.path, content: file.content },
    });
  },

  saveFile: async (projectId, path, content) => {
    await api.updateFile(projectId, path, content);
    set((s) => {
      const newTabs = s.openTabs.map((t) =>
        t.path === path ? { ...t, content, dirty: false } : t
      );
      return {
        openTabs: newTabs,
        activeFile: s.activeTabPath === path ? { path, content } : s.activeFile,
      };
    });
  },

  updateTabContent: (path, content) => {
    set((s) => {
      const newTabs = s.openTabs.map((t) =>
        t.path === path ? { ...t, content, dirty: true } : t
      );
      return {
        openTabs: newTabs,
        activeFile: s.activeTabPath === path ? { path, content } : s.activeFile,
      };
    });
  },

  closeTab: (path) => {
    set((s) => {
      const newTabs = s.openTabs.filter((t) => t.path !== path);
      let newActive = s.activeTabPath;
      if (s.activeTabPath === path) {
        const idx = s.openTabs.findIndex((t) => t.path === path);
        newActive = newTabs[Math.min(idx, newTabs.length - 1)]?.path || null;
      }
      return {
        openTabs: newTabs,
        activeTabPath: newActive,
        activeFile: getActiveFile(newTabs, newActive),
      };
    });
  },

  setActiveTab: (path) => {
    set((s) => ({
      activeTabPath: path,
      activeFile: getActiveFile(s.openTabs, path),
    }));
  },

  closeFile: () => set({ activeTabPath: null, activeFile: null }),
}));
