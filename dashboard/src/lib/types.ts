export interface DetectionEvent {
  id: number;
  event_id: string;
  camera: string;
  type: string;
  detected_at: string;
  snapshot_path: string | null;
}

export interface SseEvent {
  db_id: number;
  event_id: string;
  camera: string;
  label: string;
  detected_at: string;
  has_snapshot: boolean;
  watchlist_hit: boolean;
  matched_name: string | null;
}

export interface WatchlistPerson {
  id: number;
  name: string;
  nik: string | null;
  category: "blacklist" | "watchlist" | "whitelist";
  notes: string | null;
  enrolled_at: string;
}

export interface WatchlistPlate {
  id: number;
  plate: string;
  category: string;
  notes: string | null;
}

export interface AnalyticsSummary {
  total_24h: number;
  by_type: Record<string, number>;
  face_alerts: number;
  plate_alerts: number;
  hourly: { hour: string; count: number }[];
}
