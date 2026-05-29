"use client";

import { useEffect, useRef, useState } from "react";
import { Plus, Trash2, Upload, X } from "lucide-react";
import { api } from "@/lib/api";
import { categoryColor, cn, formatRelative } from "@/lib/utils";
import type { WatchlistPerson } from "@/lib/types";

function EnrollDialog({ onSuccess }: { onSuccess: () => void }) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const form = new FormData(e.currentTarget);
    if (!form.get("photo")) {
      setError("Please select a photo.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.watchlist.enrollPerson(form);
      if (res.detail) throw new Error(res.detail);
      setOpen(false);
      setPreview(null);
      onSuccess();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to enroll");
    } finally {
      setLoading(false);
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition-colors"
      >
        <Plus className="w-4 h-4" /> Add Person
      </button>
    );
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 className="font-semibold text-lg">Enroll Face</h2>
          <button onClick={() => { setOpen(false); setPreview(null); }} className="text-slate-400 hover:text-slate-600">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Photo upload */}
          <div
            onClick={() => fileRef.current?.click()}
            className="border-2 border-dashed border-slate-200 rounded-xl p-4 text-center cursor-pointer hover:border-blue-400 transition-colors"
          >
            {preview ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={preview} alt="preview" className="h-32 mx-auto object-cover rounded-lg" />
            ) : (
              <div className="py-4">
                <Upload className="w-8 h-8 text-slate-300 mx-auto mb-2" />
                <p className="text-sm text-slate-500">Click to upload face photo</p>
                <p className="text-xs text-slate-400 mt-1">JPG / PNG · frontal face required</p>
              </div>
            )}
            <input
              ref={fileRef}
              type="file"
              name="photo"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) setPreview(URL.createObjectURL(f));
              }}
            />
          </div>

          <input name="name" required placeholder="Full name *" className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
          <input name="nik" placeholder="NIK (optional)" className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />

          <select name="category" defaultValue="blacklist" className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
            <option value="blacklist">Blacklist</option>
            <option value="watchlist">Watchlist</option>
            <option value="whitelist">Whitelist</option>
          </select>

          <textarea name="notes" placeholder="Notes (optional)" rows={2} className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none" />

          {error && <p className="text-sm text-red-600">{error}</p>}

          <div className="flex gap-3 pt-2">
            <button type="button" onClick={() => { setOpen(false); setPreview(null); }} className="flex-1 border rounded-lg py-2 text-sm hover:bg-slate-50 transition-colors">
              Cancel
            </button>
            <button type="submit" disabled={loading} className="flex-1 bg-blue-600 text-white rounded-lg py-2 text-sm hover:bg-blue-700 disabled:opacity-50 transition-colors">
              {loading ? "Enrolling..." : "Enroll"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function FacesPage() {
  const [persons, setPersons] = useState<WatchlistPerson[]>([]);
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    api.watchlist.persons().then(setPersons).finally(() => setLoading(false));
  }

  useEffect(() => { load(); }, []);

  async function handleDelete(id: number, name: string) {
    if (!confirm(`Remove ${name} from watchlist?`)) return;
    await api.watchlist.deletePerson(id);
    load();
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Face Watchlist</h1>
          <p className="text-sm text-slate-500 mt-0.5">Enrolled persons for face recognition</p>
        </div>
        <EnrollDialog onSuccess={load} />
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-400">Loading...</div>
        ) : persons.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No persons enrolled yet. Click &ldquo;Add Person&rdquo; to start.
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50">
                <th className="text-left text-xs font-medium text-slate-500 px-4 py-3">Name</th>
                <th className="text-left text-xs font-medium text-slate-500 px-4 py-3">NIK</th>
                <th className="text-left text-xs font-medium text-slate-500 px-4 py-3">Category</th>
                <th className="text-left text-xs font-medium text-slate-500 px-4 py-3">Notes</th>
                <th className="text-left text-xs font-medium text-slate-500 px-4 py-3">Enrolled</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {persons.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50 transition-colors">
                  <td className="px-4 py-3 text-sm font-medium text-slate-900">{p.name}</td>
                  <td className="px-4 py-3 text-sm text-slate-500">{p.nik ?? "—"}</td>
                  <td className="px-4 py-3">
                    <span className={cn("text-xs font-medium px-2 py-0.5 rounded-full", categoryColor(p.category))}>
                      {p.category}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-500 max-w-xs truncate">{p.notes ?? "—"}</td>
                  <td className="px-4 py-3 text-xs text-slate-400">{formatRelative(p.enrolled_at)}</td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() => handleDelete(p.id, p.name)}
                      className="text-slate-400 hover:text-red-500 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
