import { useState, useEffect, useRef } from "react";
import { useAuthStore } from "@/lib/auth";
import { useThemeStore } from "@/lib/theme";
import { useChatListStore, type Chat } from "@/lib/chats";
import { Logo } from "@/components/ui/Logo";
import { Button } from "@/components/ui/Button";
import {
  IconPlus, IconChevronLeft, IconLogout, IconUser,
  IconSettings, IconSearch, IconPlug, IconBrain, IconShield, IconSun, IconMoon, IconCalendar,
} from "@/components/icons";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  onNewChat: () => void;
  onNavigate: (page: string) => void;
  onSelectChat: (chatId: string) => void;
  currentPage: string;
  activeChatId: string;
}

export function Sidebar({ collapsed, onToggle, onNewChat, onNavigate, onSelectChat, currentPage, activeChatId }: SidebarProps) {
  const { user, logout } = useAuthStore();
  const { theme, toggle: toggleTheme } = useThemeStore();
  const { chats, fetchChats, updateChat, deleteChat } = useChatListStore();
  const [showProfile, setShowProfile] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [showSearch, setShowSearch] = useState(false);
  const [contextMenu, setContextMenu] = useState<{ chatId: string; x: number; y: number } | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const renameRef = useRef<HTMLInputElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => { fetchChats(); }, [fetchChats]);
  useEffect(() => { if (renamingId && renameRef.current) renameRef.current.focus(); }, [renamingId]);
  useEffect(() => { if (showSearch && searchRef.current) searchRef.current.focus(); }, [showSearch]);

  const pinnedChats = chats.filter((c) => c.pinned);
  const recentChats = chats.filter((c) => !c.pinned);
  const filteredRecent = searchQuery
    ? recentChats.filter((c) => c.title.toLowerCase().includes(searchQuery.toLowerCase()))
    : recentChats;

  function handleContextMenu(e: React.MouseEvent, chatId: string) {
    e.preventDefault();
    setContextMenu({ chatId, x: e.clientX, y: e.clientY });
  }

  function handleRename(chat: Chat) {
    setRenamingId(chat.id);
    setRenameValue(chat.title);
    setContextMenu(null);
  }

  async function submitRename() {
    if (renamingId && renameValue.trim()) {
      await updateChat(renamingId, { title: renameValue.trim() });
    }
    setRenamingId(null);
  }

  async function handlePin(chat: Chat) {
    await updateChat(chat.id, { pinned: !chat.pinned });
    setContextMenu(null);
  }

  async function handleDelete(chatId: string) {
    await deleteChat(chatId);
    setContextMenu(null);
  }

  if (collapsed) {
    return (
      <div className="w-14 h-full bg-bg-surface flex flex-col items-center py-4 gap-3 transition-all duration-300">
        <button onClick={onToggle} className="p-2 rounded-pill hover:bg-bg text-text-muted transition-colors" title="Expand sidebar">
          <IconChevronLeft size={18} className="rotate-180" />
        </button>
        <button onClick={onNewChat} className="p-2 rounded-pill hover:bg-bg text-text-muted transition-colors" title="New chat">
          <IconPlus size={18} />
        </button>
      </div>
    );
  }

  return (
    <div className="w-64 lg:w-72 h-full flex flex-col p-2.5 gap-2.5 transition-all duration-300">
      <div className="flex-1 flex flex-col bg-bg-surface rounded-[20px] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3">
          <Logo size="sm" />
          <button onClick={onToggle} className="p-1.5 rounded-pill hover:bg-bg text-text-muted transition-colors" title="Collapse sidebar">
            <IconChevronLeft size={16} />
          </button>
        </div>

        {/* New Chat */}
        <div className="px-3 pb-2">
          <Button variant="primary" size="sm" className="w-full" onClick={onNewChat}>
            <IconPlus size={16} />
            New chat
          </Button>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-2.5 py-1 overflow-y-auto space-y-0.5 scrollbar-thin">
          <SidebarItem icon={<IconPlug size={16} />} label="Plugins" active={currentPage === "plugins"} onClick={() => onNavigate("plugins")} />
          <SidebarItem icon={<IconBrain size={16} />} label="Memory" active={currentPage === "memory"} onClick={() => onNavigate("memory")} />
          <SidebarItem icon={<IconCalendar size={16} />} label="Tasks" active={currentPage === "tasks"} onClick={() => onNavigate("tasks")} />
          {user?.role === "admin" && (
            <SidebarItem icon={<IconShield size={16} />} label="Admin Panel" active={currentPage === "admin"} onClick={() => onNavigate("admin")} />
          )}

          {/* Pinned */}
          {pinnedChats.length > 0 && (
            <>
              <SectionLabel>Pinned</SectionLabel>
              {pinnedChats.map((chat) => (
                <ChatItem
                  key={chat.id}
                  chat={chat}
                  active={activeChatId === chat.id}
                  renaming={renamingId === chat.id}
                  renameValue={renameValue}
                  renameRef={renameRef}
                  onRenameChange={setRenameValue}
                  onRenameSubmit={submitRename}
                  onClick={() => onSelectChat(chat.id)}
                  onContextMenu={(e) => handleContextMenu(e, chat.id)}
                />
              ))}
            </>
          )}

          {/* Recent with inline search */}
          <div className="pt-4 pb-1.5 px-2.5 flex items-center justify-between">
            <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">Recent</span>
            <button
              onClick={() => { setShowSearch(!showSearch); if (showSearch) setSearchQuery(""); }}
              className={`p-1 rounded-pill transition-colors ${showSearch ? "text-btn-primary bg-btn-primary/10" : "text-text-muted hover:text-text-primary"}`}
              title="Search chats"
            >
              <IconSearch size={13} />
            </button>
          </div>
          {showSearch && (
            <div className="px-1 pb-2 animate-fadeIn">
              <input
                ref={searchRef}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search chats..."
                className="w-full h-7 px-3 rounded-pill bg-bg border border-border-subtle text-xs text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none transition-colors"
              />
            </div>
          )}
          {filteredRecent.length === 0 ? (
            <p className="px-3 py-4 text-xs text-text-muted text-center">
              {searchQuery ? "No matches" : "No chats yet"}
            </p>
          ) : (
            filteredRecent.map((chat) => (
              <ChatItem
                key={chat.id}
                chat={chat}
                active={activeChatId === chat.id}
                renaming={renamingId === chat.id}
                renameValue={renameValue}
                renameRef={renameRef}
                onRenameChange={setRenameValue}
                onRenameSubmit={submitRename}
                onClick={() => onSelectChat(chat.id)}
                onContextMenu={(e) => handleContextMenu(e, chat.id)}
              />
            ))
          )}
        </nav>

        {/* Footer */}
        <div className="px-3 py-2.5 border-t border-border-subtle/50">
          <div className="relative">
            <div className="flex items-center gap-1.5">
              <button
                className="flex-1 flex items-center gap-2.5 px-2.5 py-2 rounded-pill hover:bg-bg transition-colors min-w-0"
                onClick={() => setShowProfile(!showProfile)}
              >
                {user?.settings?.avatar ? (
                  <img src={String(user.settings.avatar)} alt="" className="w-7 h-7 rounded-pill object-cover shrink-0" />
                ) : (
                  <div className="w-7 h-7 rounded-pill bg-btn-primary/20 flex items-center justify-center shrink-0">
                    <IconUser size={14} className="text-btn-primary" />
                  </div>
                )}
                <div className="flex-1 text-left min-w-0">
                  <p className="text-xs font-medium text-text-primary truncate">{user?.display_name || user?.username}</p>
                  <p className="text-[10px] text-text-muted leading-tight">{user?.role === "admin" ? "Admin" : "User"}</p>
                </div>
              </button>
              {/* Theme toggle - simple pill button */}
              <button
                onClick={toggleTheme}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-pill text-[11px] font-medium bg-bg border border-border-subtle text-text-muted hover:text-text-primary transition-all duration-200"
                title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              >
                {theme === "dark" ? <IconSun size={12} /> : <IconMoon size={12} />}
                {theme === "dark" ? "Light" : "Dark"}
              </button>
            </div>

            {showProfile && (
              <div className="absolute bottom-full left-0 right-0 mb-2 bg-bg-surface border border-border-subtle rounded-[16px] shadow-lg p-1.5 space-y-0.5 z-50 animate-fadeIn">
                <PopoverItem icon={<IconUser size={14} />} label="Profile" onClick={() => { setShowProfile(false); onNavigate("profile"); }} />
                <PopoverItem icon={<IconSettings size={14} />} label="Settings" onClick={() => { setShowProfile(false); onNavigate("settings"); }} />
                <div className="h-px bg-border-subtle mx-2 my-1" />
                <button
                  className="w-full flex items-center gap-2 px-3 py-1.5 text-xs text-status-danger-text hover:bg-status-danger-fill/10 rounded-pill transition-colors"
                  onClick={() => { setShowProfile(false); logout(); }}
                >
                  <IconLogout size={14} /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Context menu */}
      {contextMenu && (
        <>
          <div className="fixed inset-0 z-50" onClick={() => setContextMenu(null)} />
          <div
            className="fixed z-50 bg-bg-surface border border-border-subtle rounded-[14px] shadow-lg p-1.5 min-w-[130px] animate-fadeIn"
            style={{ left: contextMenu.x, top: contextMenu.y }}
          >
            {(() => {
              const chat = chats.find((c) => c.id === contextMenu.chatId);
              if (!chat) return null;
              return (
                <>
                  <ContextMenuItem label="Rename" onClick={() => handleRename(chat)} />
                  <ContextMenuItem label={chat.pinned ? "Unpin" : "Pin"} onClick={() => handlePin(chat)} />
                  <div className="h-px bg-border-subtle mx-1.5 my-0.5" />
                  <ContextMenuItem label="Delete" danger onClick={() => handleDelete(chat.id)} />
                </>
              );
            })()}
          </div>
        </>
      )}
    </div>
  );
}

function SidebarItem({ icon, label, active, onClick, badge }: { icon: React.ReactNode; label: string; active: boolean; onClick: () => void; badge?: string }) {
  return (
    <button
      className={`w-full flex items-center gap-2 px-2.5 py-1.5 text-sm rounded-pill transition-all duration-200 ${
        active ? "bg-btn-primary/15 text-btn-primary font-medium" : "text-text-muted hover:text-text-primary hover:bg-bg"
      }`}
      onClick={onClick}
    >
      {icon}
      <span className="truncate">{label}</span>
      {badge && (
        <span className="ml-auto text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded-pill bg-status-warning-fill/20 text-status-warning-text">
          {badge}
        </span>
      )}
    </button>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div className="pt-4 pb-1.5 px-2.5">
      <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">{children}</span>
    </div>
  );
}

function ChatItem({
  chat, active, renaming, renameValue, renameRef, onRenameChange, onRenameSubmit, onClick, onContextMenu,
}: {
  chat: Chat;
  active: boolean;
  renaming: boolean;
  renameValue: string;
  renameRef: React.RefObject<HTMLInputElement | null>;
  onRenameChange: (v: string) => void;
  onRenameSubmit: () => void;
  onClick: () => void;
  onContextMenu: (e: React.MouseEvent) => void;
}) {
  return (
    <button
      className={`w-full flex items-center gap-2 px-2.5 py-1.5 text-sm rounded-pill transition-all duration-200 group ${
        active ? "bg-btn-primary/15 text-btn-primary font-medium" : "text-text-muted hover:text-text-primary hover:bg-bg"
      }`}
      onClick={onClick}
      onContextMenu={onContextMenu}
      title={chat.title}
    >
      <span className={`w-1.5 h-1.5 rounded-pill shrink-0 ${chat.mode === "code" ? "bg-status-info-fill" : "bg-btn-primary"}`} />
      {renaming ? (
        <input
          ref={renameRef}
          value={renameValue}
          onChange={(e) => onRenameChange(e.target.value)}
          onBlur={onRenameSubmit}
          onKeyDown={(e) => { if (e.key === "Enter") onRenameSubmit(); if (e.key === "Escape") onRenameSubmit(); }}
          className="flex-1 bg-bg border border-border-subtle rounded-pill px-2 py-0.5 text-xs text-text-primary focus:outline-none focus:border-btn-primary min-w-0"
          onClick={(e) => e.stopPropagation()}
        />
      ) : (
        <span className="truncate flex-1 text-left">{chat.title}</span>
      )}
      {chat.pinned && <span className="text-[10px] text-text-muted shrink-0">pinned</span>}
    </button>
  );
}

function PopoverItem({ icon, label, onClick }: { icon: React.ReactNode; label: string; onClick: () => void }) {
  return (
    <button
      className="w-full flex items-center gap-2 px-3 py-1.5 text-xs text-text-primary hover:bg-bg rounded-pill transition-colors"
      onClick={onClick}
    >
      {icon} {label}
    </button>
  );
}

function ContextMenuItem({ label, onClick, danger }: { label: string; onClick: () => void; danger?: boolean }) {
  return (
    <button
      className={`w-full text-left px-3 py-1.5 text-xs rounded-pill transition-colors ${
        danger ? "text-status-danger-text hover:bg-status-danger-fill/10" : "text-text-primary hover:bg-bg"
      }`}
      onClick={onClick}
    >
      {label}
    </button>
  );
}
