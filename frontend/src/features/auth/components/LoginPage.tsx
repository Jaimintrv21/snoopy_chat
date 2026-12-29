import { useState, type FormEvent } from "react";
import { useAuthStore } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Logo } from "@/components/ui/Logo";

interface LoginPageProps {
  onSwitchToSignup: () => void;
}

export function LoginPage({ onSwitchToSignup }: LoginPageProps) {
  const { login, error, loading, clearError } = useAuthStore();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    await login(username, password);
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg p-4">
      <div className="w-full max-w-sm">
        <div className="flex flex-col items-center mb-8">
          <Logo size="lg" />
          <p className="mt-3 text-text-muted text-sm">Offline-first AI assistant</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-bg-surface border border-border-subtle rounded-[24px] p-6 space-y-4">
          <h2 className="text-lg font-heading-secondary font-semibold text-center">Sign in</h2>

          {error && (
            <div className="p-3 rounded-pill bg-status-danger-fill/20 text-status-danger-text text-sm text-center">
              {error}
            </div>
          )}

          <Input
            label="Username"
            value={username}
            onChange={(e) => { clearError(); setUsername(e.target.value); }}
            autoComplete="username"
            autoFocus
            required
          />

          <Input
            label="Password"
            type="password"
            value={password}
            onChange={(e) => { clearError(); setPassword(e.target.value); }}
            autoComplete="current-password"
            required
          />

          <Button type="submit" className="w-full" disabled={loading || !username || !password}>
            {loading ? "Signing in..." : "Sign in"}
          </Button>

          <p className="text-center text-sm text-text-muted">
            No account?{" "}
            <button
              type="button"
              className="text-btn-primary hover:underline"
              onClick={onSwitchToSignup}
            >
              Create one
            </button>
          </p>
        </form>
      </div>
    </div>
  );
}
