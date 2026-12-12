"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Database,
  FileText,
  FolderKanban,
  GitBranch,
  Globe,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Play,
  Search,
  Settings,
  ShieldCheck,
  Sliders,
  Sparkles,
  Sun,
  TestTube2,
  X,
} from "lucide-react";
import { useApp } from "@/lib/auth-context";
import { apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import type { HealingEvent } from "@/types";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/applications", label: "Applications", icon: Globe },
  { href: "/test-suites", label: "Test Suites", icon: TestTube2 },
  { href: "/executions", label: "Test Executions", icon: Play },
  { href: "/baselines", label: "Baseline Repository", icon: Database },
  { href: "/healing-events", label: "Healing Events", icon: Sparkles },
  { href: "/locator-history", label: "Locator History", icon: History },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/configurations", label: "Configurations", icon: Sliders },
  { href: "/integrations", label: "Integrations", icon: GitBranch },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    loading,
    projects,
    selectedProjectId,
    setSelectedProjectId,
    logout,
    theme,
    toggleTheme,
  } = useApp();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [recentEvents, setRecentEvents] = useState<HealingEvent[]>([]);

  const isAuthPage = pathname.startsWith("/login") || pathname.startsWith("/register");

  useEffect(() => {
    if (!loading && !user && !isAuthPage) {
      router.replace("/login");
    }
  }, [loading, user, isAuthPage, router]);

  useEffect(() => {
    if (!user) return;
    apiRequest<HealingEvent[]>("/healing-events?limit=5")
      .then(setRecentEvents)
      .catch(() => {});
  }, [user, pathname]);

  const breadcrumbs = useMemo(() => {
    const parts = pathname.split("/").filter(Boolean);
    if (parts.length === 0) return [{ label: "Overview", href: "/" }];
    return [
      { label: "Overview", href: "/" },
      ...parts.map((part, idx) => ({
        label: part
          .replace(/-/g, " ")
          .replace(/\b\w/g, (c) => c.toUpperCase()),
        href: "/" + parts.slice(0, idx + 1).join("/"),
      })),
    ];
  }, [pathname]);

  if (isAuthPage) {
    return <>{children}</>;
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          <Activity className="h-5 w-5 animate-pulse text-primary" />
          <span>Initializing HealWright AI Workspace...</span>
        </div>
      </div>
    );
  }

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    router.push(`/healing-events?search=${encodeURIComponent(searchQuery.trim())}`);
  };

  const renderNavLinks = (isMobile = false) => (
    <nav className="flex-1 space-y-1 px-2 py-3 overflow-y-auto">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        const active =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={() => isMobile && setMobileOpen(false)}
            title={collapsed && !isMobile ? item.label : undefined}
            className={cn(
              "group flex items-center gap-3 rounded-md px-2.5 py-2 text-sm font-medium transition-colors",
              active
                ? "bg-primary/12 text-primary border border-primary/20"
                : "text-muted-foreground hover:bg-accent hover:text-foreground border border-transparent"
            )}
          >
            <Icon className={cn("h-4 w-4 shrink-0", active && "text-primary")} />
            {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden md:flex flex-col border-r bg-card transition-all duration-200 shrink-0",
          collapsed ? "w-16" : "w-60"
        )}
      >
        <div className="flex h-14 items-center justify-between border-b px-3">
          <Link href="/" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <ShieldCheck className="h-4 w-4" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-bold leading-none">HealWright AI</div>
                <div className="text-[10px] text-muted-foreground mt-0.5">Self-Healing QA</div>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        {renderNavLinks(false)}

        <div className="border-t p-3 space-y-2">
          <button
            type="button"
            onClick={toggleTheme}
            title="Toggle theme"
            className="flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
          >
            {theme === "dark" ? <Sun className="h-4 w-4 shrink-0" /> : <Moon className="h-4 w-4 shrink-0" />}
            {!collapsed && <span>{theme === "dark" ? "Light Mode" : "Dark Mode"}</span>}
          </button>
          <div className="flex items-center gap-2.5 px-1.5 pt-1">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary/20 text-xs font-semibold text-primary">
              {user.full_name.slice(0, 2).toUpperCase()}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-medium">{user.full_name}</div>
                <div className="truncate text-[10px] text-muted-foreground">{user.role}</div>
              </div>
            )}
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-card border-r">
            <div className="flex h-14 items-center justify-between border-b px-4">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-primary" />
                <span className="font-bold text-sm">HealWright AI</span>
              </div>
              <button type="button" onClick={() => setMobileOpen(false)}>
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderNavLinks(true)}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Navbar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b bg-card/95 backdrop-blur px-4 lg:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="md:hidden rounded-md p-1.5 text-muted-foreground hover:bg-accent"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-muted-foreground truncate">
              {breadcrumbs.map((b, i) => (
                <React.Fragment key={b.href}>
                  {i > 0 && <span>/</span>}
                  <Link
                    href={b.href}
                    className={cn(
                      "hover:text-foreground transition-colors",
                      i === breadcrumbs.length - 1 && "font-medium text-foreground"
                    )}
                  >
                    {b.label}
                  </Link>
                </React.Fragment>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Global Search */}
            <form onSubmit={handleGlobalSearch} className="hidden lg:flex relative w-56">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search locators, events..."
                className="h-8 pl-8 text-xs"
              />
            </form>

            {/* Current Project Selector */}
            <Select
              value={selectedProjectId ? String(selectedProjectId) : ""}
              onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : null)}
              className="h-8 w-40 sm:w-48 text-xs"
              aria-label="Current project"
            >
              <option value="">All Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>

            {/* Documentation Link */}
            <Link href="/docs">
              <Button variant="ghost" size="icon" className="h-8 w-8" title="Framework Documentation">
                <BookOpen className="h-4 w-4" />
              </Button>
            </Link>

            {/* Notifications */}
            <div className="relative">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 relative"
                onClick={() => setNotifOpen((o) => !o)}
                title="Notifications"
              >
                <Bell className="h-4 w-4" />
                {recentEvents.length > 0 && (
                  <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary" />
                )}
              </Button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-lg border bg-card p-3 shadow-lg z-50">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold">Recent Healing Activity</span>
                    <button
                      type="button"
                      className="text-[11px] text-primary hover:underline"
                      onClick={() => setNotifOpen(false)}
                    >
                      Close
                    </button>
                  </div>
                  {recentEvents.length === 0 ? (
                    <p className="text-xs text-muted-foreground py-3 text-center">
                      No recent healing notifications.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {recentEvents.map((ev) => (
                        <Link
                          key={ev.id}
                          href={`/healing-events/${ev.id}`}
                          onClick={() => setNotifOpen(false)}
                          className="block rounded-md border p-2 text-xs hover:bg-accent"
                        >
                          <div className="font-medium truncate">{ev.element_name}</div>
                          <div className="text-[11px] text-muted-foreground truncate">
                            {ev.decision} · {(ev.confidence_score * 100).toFixed(0)}% confidence
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* User Profile Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setUserMenuOpen((o) => !o)}
                className="flex h-8 items-center gap-2 rounded-md border px-2 text-xs hover:bg-accent"
              >
                <span className="font-medium hidden sm:inline">{user.full_name}</span>
                <span className="rounded bg-primary/15 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                  {user.role}
                </span>
              </button>
              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-48 rounded-lg border bg-card p-1.5 shadow-lg z-50">
                  <Link
                    href="/settings"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2 rounded-md px-2.5 py-1.5 text-xs hover:bg-accent"
                  >
                    <Settings className="h-3.5 w-3.5" /> Account Settings
                  </Link>
                  <button
                    type="button"
                    onClick={logout}
                    className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-destructive hover:bg-destructive/10"
                  >
                    <LogOut className="h-3.5 w-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
