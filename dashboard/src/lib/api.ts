import type { AnalyticsSummary, DetectionEvent, WatchlistPerson, WatchlistPlate } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`GET ${path} → ${res.status}`);
  return res.json();
}

export const api = {
  events: {
    list: (params?: { camera?: string; event_type?: string; limit?: number }) => {
      const qs = new URLSearchParams();
      if (params?.camera) qs.set("camera", params.camera);
      if (params?.event_type) qs.set("event_type", params.event_type);
      if (params?.limit) qs.set("limit", String(params.limit));
      return get<DetectionEvent[]>(`/events/?${qs}`);
    },
    analytics: () => get<AnalyticsSummary>("/events/analytics/summary"),
  },

  watchlist: {
    persons: () => get<WatchlistPerson[]>("/watchlist/persons"),
    enrollPerson: (form: FormData) =>
      fetch(`${API}/watchlist/persons`, { method: "POST", body: form }).then((r) => r.json()),
    deletePerson: (id: number) =>
      fetch(`${API}/watchlist/persons/${id}`, { method: "DELETE" }).then((r) => r.json()),

    plates: () => get<WatchlistPlate[]>("/watchlist/plates"),
    addPlate: (body: { plate_text: string; category: string; notes?: string }) =>
      fetch(`${API}/watchlist/plates`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }).then((r) => r.json()),
    deletePlate: (id: number) =>
      fetch(`${API}/watchlist/plates/${id}`, { method: "DELETE" }).then((r) => r.json()),
  },

  snapshotUrl: (eventId: string) =>
    `${process.env.NEXT_PUBLIC_FRIGATE_URL ?? "http://localhost:5000"}/api/events/${eventId}/snapshot.jpg?crop=1&quality=85`,
};
