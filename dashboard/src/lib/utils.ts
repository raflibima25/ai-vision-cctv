import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatRelative(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  if (diff < 60_000) return "just now";
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)}m ago`;
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)}h ago`;
  return new Date(iso).toLocaleDateString();
}

export function labelColor(label: string): string {
  switch (label) {
    case "person": return "bg-blue-100 text-blue-800";
    case "car": return "bg-green-100 text-green-800";
    case "motorcycle": return "bg-yellow-100 text-yellow-800";
    case "truck": return "bg-orange-100 text-orange-800";
    default: return "bg-gray-100 text-gray-700";
  }
}

export function categoryColor(cat: string): string {
  switch (cat) {
    case "blacklist": return "bg-red-100 text-red-800";
    case "watchlist": return "bg-orange-100 text-orange-800";
    case "whitelist": return "bg-green-100 text-green-800";
    default: return "bg-gray-100 text-gray-700";
  }
}
