import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/auth";
import { LoginPage } from "./LoginPage";
import { SignupPage } from "./SignupPage";

interface AuthGateProps {
  children: React.ReactNode;
}

export function AuthGate({ children }: AuthGateProps) {
  const { user, loading, checkAuth } = useAuthStore();
  const [page, setPage] = useState<"login" | "signup">("login");

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-bg">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-btn-primary border-t-transparent rounded-full animate-spin" />
          <span className="text-sm text-text-muted">Loading...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return page === "login"
      ? <LoginPage onSwitchToSignup={() => setPage("signup")} />
      : <SignupPage onSwitchToLogin={() => setPage("login")} />;
  }

  return <>{children}</>;
}
