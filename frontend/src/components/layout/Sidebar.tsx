import { useState } from "react";
import { useAuthStore } from "@/lib/auth";
import { Logo } from "@/components/ui/Logo";
import { Button } from "@/components/ui/Button";
import { ThemeToggle } from "./ThemeToggle";
import {
  IconPlus, IconChevronLeft, IconLogout, IconUser,
  IconSettings, IconSearch, IconPlug,
} from "@/components/icons";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  onNewChat: () => void;
  onNavigate: (page: string) => void;
  currentPage: string;
}

export function Sidebar({ collapsed, onToggle, onNewChat, onNavigate, currentPage }: SidebarProps) {
  const { user, logout } = useAuthStore();
  const [showProfile, setShowProfile] = useState(false);

  if (collapsed) {
    return (
      <div className="w-16 h-full bg-bg-surface flex flex-col items-center py-4 gap-3">
        <button onClick={onToggle} className="p-2.5 rounded-pill hover:bg-bg text-text-muted transition-colors" title="Expand sidebar">
          <IconChevronLeft size={18} className="rotate-180" />
        </button>
        <button onClick={onNewChat} className="p-2.5 rounded-pill hover:bg-bg text-text-muted transition-colors" title="New chat">
          <IconPlus size={18} />
        </button>
      </div>
    );
  }

  return (
    <div className="w-72 h-full flex flex-col p-3 gap-3">
      {/* Sidebar inner container — one big pill */}
      <div className="flex-1 flex flex-col bg-bg-surface rounded-[24px] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4">
          <Logo size="sm" />
          <button onClick={onToggle} className="p-1.5 rounded-pill hover:bg-bg text-text-muted transition-colors" title="Collapse sidebar">
            <IconChevronLeft size={16} />
          </button>
        </div>

        {/* New Chat */}
        <div className="px-4 pb-3">
          <Button variant="primary" size="sm" className="w-full" onClick={onNewChat}>
            <IconPlus size={16} />
            New chat
          </Button>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-1 overflow-y-auto space-y-1">
          <SidebarItem icon={<IconSearch size={16} />} label="Search" active={currentPage === "search"} onClick={() => onNavigate("search")} />
          <SidebarItem icon={<IconPlug size={16} />} label="Plugins" active={currentPage === "plugins"} onClick={() => onNavigate("plugins")} />

          <div className="pt-4 pb-1.5 px-3">
            <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">Recent</span>
          </div>
          <p className="px-3 py-4 text-xs text-text-muted text-center">No chats yet</p>
        </nav>

        {/* Footer */}
        <div className="px-4 py-3">
          <div className="relative">
            {/* Profile button — pill shape */}
            <button
              className="w-full flex items-center gap-3 px-3 py-2.5 rounded-pill hover:bg-bg transition-colors"
              onClick={() => setShowProfile(!showProfile)}
            >
              <div className="w-8 h-8 rounded-pill bg-btn-primary/20 flex items-center justify-center">
                <IconUser size={16} className="text-btn-primary" />
              </div>
              <div className="flex-1 text-left min-w-0">
                <p className="text-sm font-medium text-text-primary truncate">{user?.display_name || user?.username}</p>
                <p className="text-[11px] text-text-muted">{user?.role === "admin" ? "Administrator" : "User"}</p>
              </div>
              <div className="flex items-center gap-1">
                <ThemeToggle />
              </div>
            </button>

            {/* Profile popover */}
            {showProfile && (
              <div className="absolute bottom-full left-0 right-0 mb-2 bg-bg-surface border border-border-subtle rounded-[20px] shadow-lg p-2 space-y-0.5 z-50">
                <button
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-sm text-text-primary hover:bg-bg rounded-pill transition-colors"
                  onClick={() => { setShowProfile(false); onNavigate("profile"); }}
                >
                  <IconUser size={15} /> Profile
                </button>
                <button
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-sm text-text-primary hover:bg-bg rounded-pill transition-colors"
                  onClick={() => { setShowProfile(false); onNavigate("settings"); }}
                >
                  <IconSettings size={15} /> Settings
                </button>
                <div className="h-px bg-border-subtle mx-2 my-1" />
                <button
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-sm text-status-danger-text hover:bg-status-danger-fill/10 rounded-pill transition-colors"
                  onClick={() => { setShowProfile(false); logout(); }}
                >
                  <IconLogout size={15} /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function SidebarItem({ icon, label, active, onClick }: { icon: React.ReactNode; label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm rounded-pill transition-colors duration-150 ${
        active ? "bg-btn-primary/15 text-btn-primary font-medium" : "text-text-muted hover:text-text-primary hover:bg-bg"
      }`}
      onClick={onClick}
    >
      {icon}
      {label}
    </button>
  );
}
