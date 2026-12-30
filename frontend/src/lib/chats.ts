import { create } from "zustand";
import { api } from "./api";

export interface Chat {
  id: string;
  title: string;
  mode: "chat" | "code";
  pinned: boolean;
  project_id: string;
  model?: string;
  created_at: string;
  updated_at: string;
}

interface ChatListStore {
  chats: Chat[];
  loading: boolean;
  fetchChats: () => Promise<void>;
  createChat: (title: string, mode: string, projectId?: string) => Promise<Chat | null>;
  updateChat: (id: string, updates: Partial<Pick<Chat, "title" | "pinned" | "project_id">>) => Promise<void>;
  deleteChat: (id: string) => Promise<void>;
  searchChats: (query: string) => Chat[];
}

export const useChatListStore = create<ChatListStore>((set, get) => ({
  chats: [],
  loading: false,

  fetchChats: async () => {
    set({ loading: true });
    try {
      const res = await api<{ chats: Chat[] }>("/api/chats");
      set({ chats: res.chats, loading: false });
    } catch {
      set({ loading: false });
    }
  },

  createChat: async (title, mode, projectId) => {
    try {
      const chat = await api<Chat>("/api/chats", {
        method: "POST",
        body: JSON.stringify({ title, mode, project_id: projectId || "" }),
      });
      set((s) => ({ chats: [chat, ...s.chats] }));
      return chat;
    } catch {
      return null;
    }
  },

  updateChat: async (id, updates) => {
    try {
      await api(`/api/chats/${id}`, {
        method: "PUT",
        body: JSON.stringify(updates),
      });
      set((s) => ({
        chats: s.chats.map((c) => (c.id === id ? { ...c, ...updates } : c)),
      }));
    } catch {}
  },

  deleteChat: async (id) => {
    try {
      await api(`/api/chats/${id}`, { method: "DELETE" });
      set((s) => ({ chats: s.chats.filter((c) => c.id !== id) }));
    } catch {}
  },

  searchChats: (query) => {
    const q = query.toLowerCase();
    return get().chats.filter((c) => c.title.toLowerCase().includes(q));
  },
}));
