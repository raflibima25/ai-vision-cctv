"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Car, LayoutDashboard, Shield, Users } from "lucide-react";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/events", label: "Live Feed", icon: Activity },
  { href: "/watchlist/faces", label: "Face Watchlist", icon: Users },
  { href: "/watchlist/plates", label: "Plate Watchlist", icon: Car },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="fixed inset-y-0 left-0 w-56 bg-slate-900 flex flex-col z-20">
      <div className="flex items-center gap-2 px-5 py-5 border-b border-slate-700">
        <Shield className="w-5 h-5 text-blue-400" />
        <span className="text-white font-semibold text-sm tracking-wide">CCTV AI Vision</span>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {nav.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              "flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors",
              pathname.startsWith(href)
                ? "bg-blue-600 text-white"
                : "text-slate-400 hover:text-white hover:bg-slate-800"
            )}
          >
            <Icon className="w-4 h-4 shrink-0" />
            {label}
          </Link>
        ))}
      </nav>

      <div className="px-5 py-4 border-t border-slate-700">
        <p className="text-xs text-slate-500">POC v0.1 · Imigrasi</p>
      </div>
    </aside>
  );
}
