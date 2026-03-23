"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useProjectStore } from "@/stores/projectStore";
import ProjectCard from "@/components/dashboard/ProjectCard";
import NewProjectDialog from "@/components/dashboard/NewProjectDialog";

export default function DashboardPage() {
  const router = useRouter();
  const { projects, loadProjects, deleteProject } = useProjectStore();
  const [showNew, setShowNew] = useState(false);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  return (
    <div className="min-h-screen bg-[var(--bg-primary)]">
      {/* Header */}
      <header className="border-b border-[var(--border)] px-6 py-4">
        <div className="max-w-5xl mx-auto flex items-center justify-between">
          <h1 className="text-xl font-bold">fAgent</h1>
          <span className="text-sm text-[var(--text-secondary)]">
            AI Flutter App Builder
          </span>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-5xl mx-auto px-6 py-8">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold">Your Projects</h2>
          <button
            onClick={() => setShowNew(true)}
            className="px-4 py-2 bg-[var(--accent)] hover:bg-[var(--accent-hover)] rounded-lg text-sm font-medium transition-colors"
          >
            + New Project
          </button>
        </div>

        {projects.length === 0 ? (
          <div className="text-center py-20 text-[var(--text-secondary)]">
            <p className="text-lg mb-2">No projects yet</p>
            <p className="text-sm">Create your first Flutter app with AI</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {projects.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                onClick={() => router.push(`/project/${project.id}`)}
                onDelete={() => deleteProject(project.id)}
              />
            ))}
          </div>
        )}
      </main>

      {showNew && (
        <NewProjectDialog
          onClose={() => setShowNew(false)}
          onCreate={(project) => {
            setShowNew(false);
            router.push(`/project/${project.id}`);
          }}
        />
      )}
    </div>
  );
}
