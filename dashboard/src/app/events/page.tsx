"use client";

import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Camera, Car, User, Wifi } from "lucide-react";
import { api } from "@/lib/api";
import { cn, formatRelative, labelColor } from "@/lib/utils";
import { CameraView } from "@/components/camera-view";
import type { AnalyticsSummary, DetectionEvent, SseEvent } from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const FRIGATE_URL = process.env.NEXT_PUBLIC_FRIGATE_URL ?? "/frigate";
const GO2RTC_URL = process.env.NEXT_PUBLIC_GO2RTC_URL ?? "http://localhost:1984";

const CAMERAS: string[] = (process.env.NEXT_PUBLIC_CAMERAS ?? "webcam_c270").split(",");

function StatCard({ label, value, icon: Icon, highlight }: {
  label: string; value: number; icon: React.ElementType; highlight?: boolean;
}) {
  return (
    <div className={cn(
      "bg-white rounded-xl border p-5 flex items-center gap-4",
      highlight && value > 0 ? "border-red-200 bg-red-50" : "border-slate-200"
    )}>
      <div className={cn("p-2.5 rounded-lg", highlight && value > 0 ? "bg-red-100" : "bg-slate-100")}>
        <Icon className={cn("w-5 h-5", highlight && value > 0 ? "text-red-600" : "text-slate-600")} />
      </div>
      <div>
        <p className="text-2xl font-bold text-slate-900">{value}</p>
        <p className="text-xs text-slate-500 mt-0.5">{label}</p>
      </div>
    </div>
  );
}

function EventRow({ event, live }: { event: DetectionEvent | SseEvent; live?: boolean }) {
  const isDetection = "type" in event;
  const label = isDetection ? event.type : event.label;
  const eventId = event.event_id;
  const camera = event.camera;
  const time = event.detected_at;
  const watchlistHit = !isDetection && event.watchlist_hit;
  const hasSnapshot = isDetection ? !!event.snapshot_path : event.has_snapshot;

  return (
    <div className={cn(
      "flex items-center gap-4 p-3 rounded-lg border transition-all",
      live ? "border-blue-200 bg-blue-50" : "border-slate-100 bg-white",
      watchlistHit && "!border-red-200 !bg-red-50"
    )}>
      {hasSnapshot ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`${FRIGATE_URL}/api/events/${eventId}/snapshot.jpg?crop=1&quality=70`}
          alt="snapshot"
          className="w-16 h-12 object-cover rounded-md shrink-0 bg-slate-100"
          onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
        />
      ) : (
        <div className="w-16 h-12 rounded-md bg-slate-100 flex items-center justify-center shrink-0">
          <Camera className="w-4 h-4 text-slate-400" />
        </div>
      )}

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={cn("text-xs font-medium px-2 py-0.5 rounded-full", labelColor(label))}>
            {label}
          </span>
          {watchlistHit && (
            <span className="flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full bg-red-100 text-red-700">
              <AlertTriangle className="w-3 h-3" /> WATCHLIST
            </span>
          )}
          {live && <span className="text-xs text-blue-600 font-medium">● LIVE</span>}
        </div>
        <p className="text-sm text-slate-700 mt-1 truncate">
          <span className="font-medium">{camera}</span>
          {!isDetection && event.matched_name && (
            <span className="text-slate-500"> · {event.matched_name}</span>
          )}
        </p>
      </div>

      <p className="text-xs text-slate-400 shrink-0">{formatRelative(time)}</p>
    </div>
  );
}

export default function EventsPage() {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [history, setHistory] = useState<DetectionEvent[]>([]);
  const [liveEvents, setLiveEvents] = useState<SseEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);
  const liveCountRef = useRef(0);

  useEffect(() => {
    api.events.analytics().then(setAnalytics).catch(console.error);
    api.events.list({ limit: 30 }).then(setHistory).catch(console.error);
  }, []);

  useEffect(() => {
    const es = new EventSource(`${API_URL}/events/stream`);
    esRef.current = es;
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    es.onmessage = (e) => {
      try {
        const ev: SseEvent = JSON.parse(e.data);
        setLiveEvents((prev) => [ev, ...prev].slice(0, 50));
        liveCountRef.current += 1;
        if (liveCountRef.current % 5 === 0) {
          api.events.analytics().then(setAnalytics).catch(console.error);
        }
      } catch {}
    };
    return () => es.close();
  }, []);

  const total = analytics?.total_24h ?? 0;
  const persons = analytics?.by_type?.person ?? 0;
  const vehicles = (analytics?.by_type?.car ?? 0) + (analytics?.by_type?.motorcycle ?? 0);
  const alerts = (analytics?.face_alerts ?? 0) + (analytics?.plate_alerts ?? 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Live Feed</h1>
          <p className="text-sm text-slate-500 mt-0.5">Camera monitoring · last 24h stats</p>
        </div>
        <div className={cn(
          "flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full font-medium",
          connected ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"
        )}>
          <Wifi className="w-3.5 h-3.5" />
          {connected ? "Event stream connected" : "Connecting..."}
        </div>
      </div>

      {/* Camera grid */}
      <div className={cn(
        "grid gap-4",
        CAMERAS.length === 1 ? "grid-cols-1 max-w-2xl" : "grid-cols-2"
      )}>
        {CAMERAS.map((cam) => (
          <CameraView key={cam} name={cam} go2rtcUrl={GO2RTC_URL} frigateUrl={FRIGATE_URL} />
        ))}
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard label="Events (24h)" value={total} icon={Camera} />
        <StatCard label="Persons detected" value={persons} icon={User} />
        <StatCard label="Vehicles detected" value={vehicles} icon={Car} />
        <StatCard label="Watchlist alerts" value={alerts} icon={AlertTriangle} highlight />
      </div>

      {/* Event columns */}
      <div className="grid grid-cols-2 gap-6">
        <div>
          <h2 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
            <span className="w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
            Real-time ({liveEvents.length})
          </h2>
          {liveEvents.length === 0 ? (
            <div className="text-center py-10 text-sm text-slate-400 bg-white rounded-xl border border-slate-200">
              Waiting for camera events...
            </div>
          ) : (
            <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">
              {liveEvents.map((ev) => (
                <EventRow key={`${ev.event_id}-live`} event={ev} live />
              ))}
            </div>
          )}
        </div>

        <div>
          <h2 className="text-sm font-semibold text-slate-700 mb-3">Recent history</h2>
          <div className="space-y-2 max-h-[500px] overflow-y-auto pr-1">
            {history.map((ev) => (
              <EventRow key={ev.id} event={ev} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
