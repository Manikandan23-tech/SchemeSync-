
import { useEffect, useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { getHealth } from "../services/api";
import NotificationBell from "./notifications/NotificationBell";

const navLinkClasses = ({ isActive }: { isActive: boolean }): string =>
  `whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
    isActive
      ? "bg-[#45D6C5] text-[#102C35]"
      : "text-[#D5E5E5] hover:bg-[#23616B] hover:text-white"
  }`;

export default function Header() {
  const [backendOk, setBackendOk] = useState<boolean | null>(null);

  useEffect(() => {
    let mounted = true;

    getHealth()
      .then(() => {
        if (mounted) setBackendOk(true);
      })
      .catch(() => {
        if (mounted) setBackendOk(false);
      });

    return () => {
      mounted = false;
    };
  }, []);

  return (
    <header className="sticky top-0 z-50 border-b border-[#31535B] bg-[#174653] shadow-lg">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link to="/" className="flex shrink-0 items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#45D6C5] text-sm font-extrabold text-[#102C35]">
          SS
          </span>
          <span className="text-xl font-bold tracking-tight text-[#F0F7F6]">
            SchemeSync
          </span>
        </Link>

        <nav className="flex flex-1 flex-wrap items-center justify-end gap-1 sm:gap-2">
          <NavLink to="/dashboard" className={navLinkClasses}>
            Dashboard
          </NavLink>

          <NavLink to="/opportunities" className={navLinkClasses}>
            Opportunities
          </NavLink>

          <NavLink to="/tracker" className={navLinkClasses}>
            Tracker
          </NavLink>

          <NavLink to="/chat" className={navLinkClasses}>
            AI Chat
          </NavLink>

          <div className="flex items-center gap-2 pl-1">
            <NotificationBell />

            <NavLink
              to="/admin"
              className="whitespace-nowrap rounded-lg border border-[#45D6C5]/40 px-3 py-2 text-sm font-semibold text-[#45D6C5] transition-colors hover:bg-[#23616B]"
            >
              Admin
            </NavLink>
          </div>

          <span
            className="flex items-center gap-2 rounded-full border border-[#52717A] bg-[#102C35] px-3 py-2 text-xs font-medium text-[#D5E5E5]"
            title="Backend connection status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOk === null
                  ? "bg-yellow-400"
                  : backendOk
                    ? "bg-[#45D6C5]"
                    : "bg-red-400"
              }`}
            />
            {backendOk === null
              ? "Checking"
              : backendOk
                ? "Connected"
                : "Offline"}
          </span>
        </nav>
      </div>
    </header>
  );
}
