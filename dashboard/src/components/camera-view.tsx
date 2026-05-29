"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

interface Props {
  name: string;
  go2rtcUrl?: string;
  frigateUrl?: string;
}

type Mode = "webrtc" | "webp";

/**
 * Camera live view — two-tier fallback:
 *
 * 1. go2rtc video-rtc web component: dynamically imported as ES module
 *    (`import()` not <script> — video-rtc.js uses `export class`).
 *    Connects via WebSocket ws:// to go2rtc, negotiates WebRTC → MSE → HLS.
 *    Native H.264, no transcoding.
 *
 * 2. webp polling (200ms via Frigate): last resort ~5fps.
 */
export function CameraView({
  name,
  go2rtcUrl = "http://localhost:1984",
  frigateUrl = "/frigate",
}: Props) {
  const [mode, setMode] = useState<Mode>("webrtc");
  const [alive, setAlive] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollSeqRef = useRef(0);

  // Load go2rtc's VideoRTC class via dynamic ES module import, mount web component
  useEffect(() => {
    if (mode !== "webrtc" || !containerRef.current) return;

    const container = containerRef.current;
    let videoEl: HTMLElement | null = null;
    let cancelled = false;
    let aliveTimer: ReturnType<typeof setTimeout> | null = null;

    async function setup() {
      // Dynamic import handles `export class VideoRTC` correctly (unlike <script> tag)
      if (!customElements.get("video-rtc")) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const mod = await import(/* webpackIgnore: true */ `${go2rtcUrl}/video-rtc.js` as any);
        if (!customElements.get("video-rtc")) {
          customElements.define("video-rtc", mod.VideoRTC);
        }
      }

      if (cancelled) return;

      videoEl = document.createElement("video-rtc") as HTMLElement;
      Object.assign(videoEl.style, {
        width: "100%",
        height: "100%",
        display: "block",
      });

      // Append to DOM first (isConnected=true), then set src via property setter —
      // setAttribute() does NOT trigger the set src() setter (no attributeChangedCallback).
      // The setter calls new WebSocket(wsURL) and requires ws:// scheme.
      container.appendChild(videoEl);
      const wsUrl = go2rtcUrl.replace(/^http/, "ws") + `/api/ws?src=${name}`;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (videoEl as any).src = wsUrl;

      aliveTimer = setTimeout(() => setAlive(true), 4000);
    }

    setup().catch(() => {
      if (!cancelled) setMode("webp");
    });

    return () => {
      cancelled = true;
      if (aliveTimer) clearTimeout(aliveTimer);
      if (videoEl && container.contains(videoEl)) {
        container.removeChild(videoEl);
      }
    };
  }, [mode, go2rtcUrl, name]);

  // webp polling — only active in fallback mode
  useEffect(() => {
    if (mode !== "webp") return;
    let destroyed = false;

    function poll() {
      if (destroyed) return;
      const seq = ++pollSeqRef.current;
      const url = `${frigateUrl}/api/${name}/latest.webp?height=480&t=${Date.now()}`;
      const tmp = new Image();
      tmp.onload = () => {
        if (destroyed || seq !== pollSeqRef.current) return;
        if (imgRef.current) imgRef.current.src = tmp.src;
        setAlive(true);
        timerRef.current = setTimeout(poll, 200);
      };
      tmp.onerror = () => {
        if (destroyed || seq !== pollSeqRef.current) return;
        setAlive(false);
        timerRef.current = setTimeout(poll, 1000);
      };
      tmp.src = url;
    }

    poll();
    return () => {
      destroyed = true;
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [mode, name, frigateUrl]);

  return (
    <div className="bg-black rounded-xl overflow-hidden relative group" style={{ aspectRatio: "16/9" }}>
      {mode === "webrtc" ? (
        <div ref={containerRef} className="w-full h-full" />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          ref={imgRef}
          alt={name}
          className="w-full h-full object-cover"
        />
      )}

      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/70 to-transparent px-3 py-2 flex items-center justify-between opacity-0 group-hover:opacity-100 transition-opacity">
        <span className="text-white text-xs font-medium">{name}</span>
        <div className="flex items-center gap-2">
          {mode === "webrtc" && (
            <span className="text-xs text-blue-300/70">WebRTC</span>
          )}
          {mode === "webp" && (
            <span className="text-xs text-yellow-300/70">fallback 5fps</span>
          )}
          <span className={cn(
            "flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium",
            alive ? "bg-green-500/80 text-white" : "bg-yellow-500/80 text-white"
          )}>
            <span className={cn("w-1.5 h-1.5 rounded-full bg-white", alive && "animate-pulse")} />
            {alive ? "LIVE" : "CONNECTING"}
          </span>
        </div>
      </div>
    </div>
  );
}
