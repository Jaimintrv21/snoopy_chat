import { useState, useCallback } from "react";
import { AuthGate } from "@/features/auth/components/AuthGate";
import { Sidebar } from "@/components/layout/Sidebar";
import { ChatView } from "@/features/chat/components/ChatView";
import { StatusPill } from "@/features/status/components/StatusPill";
import { ProfilePage } from "@/features/profile/components/ProfilePage";

export function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [currentPage, setCurrentPage] = useState("chat");

  const handleNewChat = useCallback(() => {
    setCurrentPage("chat");
  }, []);

  return (
    <AuthGate>
      <div className="flex h-screen bg-bg overflow-hidden">
        <Sidebar
          collapsed={sidebarCollapsed}
          onToggle={() => setSidebarCollapsed((s) => !s)}
          onNewChat={handleNewChat}
          onNavigate={setCurrentPage}
          currentPage={currentPage}
        />

        <main className="flex-1 relative overflow-hidden">
          {currentPage === "chat" && <ChatView />}
          {(currentPage === "profile" || currentPage === "settings") && <ProfilePage />}

          <StatusPill />
        </main>
      </div>
    </AuthGate>
  );
}
