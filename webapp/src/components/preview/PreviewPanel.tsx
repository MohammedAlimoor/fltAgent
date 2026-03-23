"use client";

import { useState, useRef, useCallback } from "react";

type DeviceSize = "mobile" | "tablet" | "desktop";

interface DeviceConfig {
  width: number | "100%";
  height: number | "100%";
  label: string;
}

const DEVICE_SIZES: Record<DeviceSize, DeviceConfig> = {
  mobile: { width: 375, height: 812, label: "Mobile" },
  tablet: { width: 768, height: 1024, label: "Tablet" },
  desktop: { width: "100%", height: "100%", label: "Desktop" },
};

type PreviewState = "idle" | "starting" | "running" | "error";

interface Props {
  url?: string | null;
  version?: string | null;
  onStart?: () => void;
  isStarting?: boolean;
}

export default function PreviewPanel({ url, version, onStart, isStarting }: Props) {
  const [deviceSize, setDeviceSize] = useState<DeviceSize>("mobile");
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const handleRefresh = useCallback(() => {
    if (iframeRef.current) {
      iframeRef.current.src = iframeRef.current.src;
    }
  }, []);

  const config = DEVICE_SIZES[deviceSize];
  const iframeSrc = url && version ? `${url}?v=${version}` : url || "";
  const hasPreview = !!url;

  // Empty state - no preview running
  if (!hasPreview) {
    return (
      <div className="h-full flex flex-col bg-[var(--bg-primary)]">
        {/* Toolbar - same height for consistency */}
        <div className="h-[38px] bg-[var(--bg-secondary)] border-b border-[var(--border)] flex items-center px-3 shrink-0">
          <span className="text-[12px] text-[var(--text-secondary)]">Preview</span>
        </div>

        {/* Empty state content */}
        <div className="flex-1 flex flex-col items-center justify-center bg-[#0d0d0d] p-8">
          {/* Monitor icon */}
          <svg width="48" height="48" viewBox="0 0 24 24" className="mb-4 text-[var(--text-muted)] opacity-40">
            <path
              fill="currentColor"
              d="M21 2H3c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h7l-2 3v1h8v-1l-2-3h7c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H3V4h18v12z"
            />
          </svg>

          {isStarting ? (
            <>
              <div className="flex items-center gap-3 mb-2">
                <span className="w-4 h-4 border-2 border-[var(--accent)] border-t-transparent rounded-full animate-spin" />
                <span className="text-[14px] text-[var(--text-secondary)]">Starting dev server...</span>
              </div>
              <p className="text-[12px] text-[var(--text-muted)] text-center max-w-[280px]">
                This may take a minute on first build
              </p>
            </>
          ) : (
            <>
              <p className="text-[13px] text-[var(--text-secondary)] mb-1">No preview running</p>
              <p className="text-[12px] text-[var(--text-muted)] text-center max-w-[280px] mb-5">
                The preview will start automatically when the agent builds your app, or you can start it manually.
              </p>
              <button
                onClick={onStart}
                className="flex items-center gap-2 px-4 py-2 rounded-md bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white text-[13px] font-medium transition-colors"
              >
                <svg width="14" height="14" viewBox="0 0 16 16">
                  <path fill="currentColor" d="M5 3l8 5-8 5V3z" />
                </svg>
                Start Preview
              </button>
            </>
          )}
        </div>
      </div>
    );
  }

  // Active preview
  return (
    <div className="h-full flex flex-col bg-[var(--bg-primary)]">
      {/* Toolbar */}
      <div className="h-[38px] bg-[var(--bg-secondary)] border-b border-[var(--border)] flex items-center px-3 gap-1 shrink-0">
        {/* Device size toggles */}
        {(Object.keys(DEVICE_SIZES) as DeviceSize[]).map((size) => (
          <button
            key={size}
            onClick={() => setDeviceSize(size)}
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-[12px] transition-colors ${
              deviceSize === size
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-active)] hover:bg-[var(--bg-hover)]"
            }`}
          >
            {/* Device icons */}
            {size === "mobile" && (
              <svg width="12" height="12" viewBox="0 0 16 16">
                <path fill="currentColor" d="M5 1a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2V3a2 2 0 0 0-2-2H5zm0 1h6a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zm3 10.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5z" />
              </svg>
            )}
            {size === "tablet" && (
              <svg width="12" height="12" viewBox="0 0 16 16">
                <path fill="currentColor" d="M3 1a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V3a2 2 0 0 0-2-2H3zm0 1h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zm5 10.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5z" />
              </svg>
            )}
            {size === "desktop" && (
              <svg width="12" height="12" viewBox="0 0 16 16">
                <path fill="currentColor" d="M2 3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V3zm1 0v8h10V3H3zm3 10h4v1H6v-1z" />
              </svg>
            )}
            {DEVICE_SIZES[size].label}
          </button>
        ))}

        {/* Separator */}
        <div className="w-[1px] h-[18px] bg-[var(--border)] mx-1" />

        {/* Refresh button */}
        <button
          onClick={handleRefresh}
          className="p-1.5 rounded text-[var(--text-secondary)] hover:text-[var(--text-active)] hover:bg-[var(--bg-hover)] transition-colors"
          title="Refresh preview"
        >
          <svg width="14" height="14" viewBox="0 0 16 16">
            <path
              fill="currentColor"
              d="M13.451 5.609l-.579-.939-1.068.812-.076.094c.335.547.53 1.186.53 1.871a3.56 3.56 0 01-3.556 3.556 3.56 3.56 0 01-3.556-3.556A3.56 3.56 0 018.702 3.89c.468 0 .91.091 1.318.258L8.984 5.182l1.082.012L12.26 3h-1.1l-.323.323A4.64 4.64 0 008.702 2.78c-2.533 0-4.592 2.06-4.592 4.592s2.06 4.593 4.592 4.593c2.534 0 4.593-2.06 4.593-4.593a4.57 4.57 0 00-.844-2.763z"
            />
          </svg>
        </button>

        {/* Size indicator */}
        <span className="ml-auto text-[11px] text-[var(--text-muted)]">
          {config.width === "100%" ? "Full Width" : `${config.width} × ${config.height}`}
        </span>
      </div>

      {/* Preview area */}
      <div className="flex-1 flex items-center justify-center overflow-auto bg-[#0d0d0d] p-4">
        <div
          style={{
            width: config.width === "100%" ? "100%" : config.width,
            height: config.height === "100%" ? "100%" : config.height,
            maxWidth: "100%",
            maxHeight: "100%",
          }}
          className={
            deviceSize !== "desktop"
              ? "rounded-[12px] border border-[var(--border)] shadow-2xl overflow-hidden"
              : "w-full h-full"
          }
        >
          <iframe
            ref={iframeRef}
            src={iframeSrc}
            className="w-full h-full bg-white"
            title="Flutter Web Preview"
            sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
          />
        </div>
      </div>
    </div>
  );
}
