import { useState, useCallback, useEffect } from "react";
import { AuthGate } from "@/features/auth/components/AuthGate";
import { Sidebar } from "@/components/layout/Sidebar";
import { ChatView } from "@/features/chat/components/ChatView";
import { StatusPill } from "@/features/status/components/StatusPill";
import { ProfilePage } from "@/features/profile/components/ProfilePage";
import { MemoryManager } from "@/features/memory/components/MemoryManager";
import { PluginManager } from "@/features/plugins/components/PluginManager";
import { AdminPanel } from "@/features/admin/components/AdminPanel";
import { TasksPage } from "@/features/tasks/components/TasksPage";
import { TaskNotifier } from "@/features/tasks/components/TaskNotifier";
import { IconMenu } from "@/components/icons";

function useIsMobile(breakpoint = 640) {
  const [isMobile, setIsMobile] = useState(window.innerWidth < breakpoint);
  useEffect(() => {
    function handleResize() { setIsMobile(window.innerWidth < breakpoint); }
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, [breakpoint]);
  return isMobile;
}

export function App() {
  const isMobile = useIsMobile();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(isMobile);
  const [currentPage, setCurrentPage] = useState("chat");
  const [activeChatId, setActiveChatId] = useState("");

  useEffect(() => {
    if (isMobile) setSidebarCollapsed(true);
  }, [isMobile]);

  const handleNewChat = useCallback(() => {
    setActiveChatId("");
    setCurrentPage("chat");
    if (isMobile) setSidebarCollapsed(true);
  }, [isMobile]);

  const handleSelectChat = useCallback((chatId: string) => {
    setActiveChatId(chatId);
    setCurrentPage("chat");
    if (isMobile) setSidebarCollapsed(true);
  }, [isMobile]);

  const handleNavigate = useCallback((page: string) => {
    setCurrentPage(page);
    if (isMobile) setSidebarCollapsed(true);
  }, [isMobile]);

  return (
    <AuthGate>
      <div className="flex h-screen bg-bg overflow-hidden">
        {/* Mobile overlay */}
        {isMobile && !sidebarCollapsed && (
          <div className="fixed inset-0 bg-black/40 z-30 animate-fadeIn" onClick={() => setSidebarCollapsed(true)} />
        )}

        {/* Sidebar */}
        <div
          className={`shrink-0 transition-all duration-300 ${
            isMobile
              ? sidebarCollapsed
                ? "hidden"
                : "fixed inset-y-0 left-0 z-40"
              : ""
          }`}
        >
          <Sidebar
            collapsed={sidebarCollapsed && !isMobile}
            onToggle={() => setSidebarCollapsed((s) => !s)}
            onNewChat={handleNewChat}
            onNavigate={handleNavigate}
            onSelectChat={handleSelectChat}
            currentPage={currentPage}
            activeChatId={activeChatId}
          />
        </div>

        <main className="flex-1 min-w-0 relative overflow-hidden">
          {/* Mobile header */}
          {isMobile && sidebarCollapsed && (
            <div className="flex items-center gap-3 px-4 py-3 bg-bg-surface border-b border-border-subtle">
              <button
                onClick={() => setSidebarCollapsed(false)}
                className="p-2 rounded-pill hover:bg-bg text-text-muted transition-colors"
              >
                <IconMenu size={20} />
              </button>
              <span className="text-sm font-heading font-semibold text-text-primary">Snoopy Chat</span>
            </div>
          )}

          <div className="h-full animate-fadeIn">
            {currentPage === "chat" && <ChatView chatId={activeChatId} onChatCreated={setActiveChatId} />}
            {currentPage === "memory" && <MemoryManager onClose={() => setCurrentPage("chat")} />}
            {currentPage === "plugins" && <PluginManager onClose={() => setCurrentPage("chat")} />}
            {currentPage === "admin" && <AdminPanel onClose={() => setCurrentPage("chat")} />}
            {currentPage === "tasks" && <TasksPage onClose={() => setCurrentPage("chat")} />}
            {(currentPage === "profile" || currentPage === "settings") && <ProfilePage />}
          </div>

          <StatusPill />
        </main>

        <TaskNotifier />
      </div>
    </AuthGate>
  );
}
