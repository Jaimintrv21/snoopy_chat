import { create } from "zustand";
import { api, setCsrfToken, ApiError } from "./api";

const DEV_BYPASS = import.meta.env.DEV;

const DEV_USER: User = {
  id: "dev-admin-001",
  username: "admin",
  first_name: "Dev",
  surname: "Admin",
  display_name: "Dev Admin",
  role: "admin",
  status: "active",
  email: "admin@localhost",
};

export interface User {
  id: string;
  username: string;
  first_name: string;
  surname: string;
  display_name: string;
  role: "admin" | "user";
  status: string;
  email?: string;
  avatar?: string;
  settings?: Record<string, unknown>;
  temp_password?: boolean;
}

interface AuthStore {
  user: User | null;
  loading: boolean;
  error: string;
  login: (username: string, password: string) => Promise<boolean>;
  signup: (data: { username: string; password: string; first_name?: string; surname?: string; email?: string }) => Promise<boolean>;
  logout: () => Promise<void>;
  checkAuth: () => Promise<void>;
  clearError: () => void;
}

export const useAuthStore = create<AuthStore>((set) => ({
  user: null,
  loading: true,
  error: "",

  login: async (username, password) => {
    set({ error: "", loading: true });
    try {
      const res = await api<{ user: User; csrf_token: string; temp_password?: boolean }>(
        "/api/auth/login",
        { method: "POST", body: JSON.stringify({ username, password }) },
      );
      setCsrfToken(res.csrf_token);
      set({ user: res.user, loading: false });
      return true;
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Login failed";
      set({ error: msg, loading: false });
      return false;
    }
  },

  signup: async (data) => {
    set({ error: "", loading: true });
    try {
      const res = await api<{ user: User; csrf_token: string; is_first_user: boolean }>(
        "/api/auth/signup",
        { method: "POST", body: JSON.stringify(data) },
      );
      setCsrfToken(res.csrf_token);
      set({ user: res.user, loading: false });
      return true;
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Sign-up failed";
      set({ error: msg, loading: false });
      return false;
    }
  },

  logout: async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {}
    setCsrfToken("");
    set({ user: null });
  },

  checkAuth: async () => {
    set({ loading: true });
    try {
      const res = await api<{ user: User }>("/api/auth/me");
      set({ user: res.user, loading: false });
    } catch {
      if (DEV_BYPASS) {
        set({ user: DEV_USER, loading: false });
      } else {
        set({ user: null, loading: false });
      }
    }
  },

  clearError: () => set({ error: "" }),
}));
