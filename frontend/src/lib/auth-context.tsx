"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "@/lib/api";
import type { Project, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  projects: Project[];
  selectedProjectId: number | null;
  setSelectedProjectId: (id: number | null) => void;
  refreshProjects: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => void;
  theme: "dark" | "light";
  toggleTheme: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectIdState] = useState<number | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");

  useEffect(() => {
    const savedTheme = localStorage.getItem("healwright_theme") as "dark" | "light" | null;
    const initial = savedTheme || "dark";
    setTheme(initial);
    document.documentElement.classList.toggle("dark", initial === "dark");
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      localStorage.setItem("healwright_theme", next);
      document.documentElement.classList.toggle("dark", next === "dark");
      return next;
    });
  }, []);

  const setSelectedProjectId = useCallback((id: number | null) => {
    setSelectedProjectIdState(id);
    if (id === null) {
      localStorage.removeItem("healwright_project_id");
    } else {
      localStorage.setItem("healwright_project_id", String(id));
    }
  }, []);

  const refreshProjects = useCallback(async () => {
    try {
      const list = await apiRequest<Project[]>("/projects");
      setProjects(list);
      const savedId = localStorage.getItem("healwright_project_id");
      if (savedId && list.some((p) => p.id === Number(savedId))) {
        setSelectedProjectIdState(Number(savedId));
      } else if (list.length > 0 && selectedProjectId === null) {
        setSelectedProjectIdState(list[0].id);
      }
    } catch {
      // ignore if unauthenticated
    }
  }, [selectedProjectId]);

  useEffect(() => {
    const init = async () => {
      const token = getStoredToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const me = await apiRequest<User>("/auth/me");
        setUser(me);
        await refreshProjects();
      } catch {
        setStoredToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [refreshProjects]);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    await refreshProjects();
  };

  const register = async (email: string, fullName: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: User }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name: fullName, password, role: "qa_engineer" }),
    });
    setStoredToken(res.access_token);
    setUser(res.user);
    await refreshProjects();
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setProjects([]);
    window.location.href = "/login";
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        projects,
        selectedProjectId,
        setSelectedProjectId,
        refreshProjects,
        login,
        register,
        logout,
        theme,
        toggleTheme,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
