import { useState, type FormEvent } from "react";
import { useAuthStore } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Logo } from "@/components/ui/Logo";

interface SignupPageProps {
  onSwitchToLogin: () => void;
}

export function SignupPage({ onSwitchToLogin }: SignupPageProps) {
  const { signup, error, loading, clearError } = useAuthStore();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [firstName, setFirstName] = useState("");
  const [surname, setSurname] = useState("");
  const [email, setEmail] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (password.length < 6) return;
    await signup({ username, password, first_name: firstName, surname, email });
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-bg p-4">
      <div className="w-full max-w-sm">
        <div className="flex flex-col items-center mb-8">
          <Logo size="lg" />
          <p className="mt-3 text-text-muted text-sm">Create your account</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-bg-surface border border-border-subtle rounded-card p-6 space-y-4">
          <h2 className="text-lg font-heading-secondary font-semibold text-center">Sign up</h2>

          {error && (
            <div className="p-3 rounded-button bg-status-danger-fill/20 text-status-danger-text text-sm">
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
            minLength={2}
          />

          <div className="grid grid-cols-2 gap-3">
            <Input
              label="First name"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
            />
            <Input
              label="Surname"
              value={surname}
              onChange={(e) => setSurname(e.target.value)}
            />
          </div>

          <Input
            label="Email (optional, stored only)"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />

          <Input
            label="Password"
            type="password"
            value={password}
            onChange={(e) => { clearError(); setPassword(e.target.value); }}
            autoComplete="new-password"
            required
            minLength={6}
            error={password.length > 0 && password.length < 6 ? "At least 6 characters" : ""}
          />

          <Button type="submit" className="w-full" disabled={loading || !username || password.length < 6}>
            {loading ? "Creating..." : "Create account"}
          </Button>

          <p className="text-center text-sm text-text-muted">
            Already have an account?{" "}
            <button
              type="button"
              className="text-btn-primary hover:underline"
              onClick={onSwitchToLogin}
            >
              Sign in
            </button>
          </p>
        </form>
      </div>
    </div>
  );
}
