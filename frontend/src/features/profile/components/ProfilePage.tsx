import { useState } from "react";
import { useAuthStore } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { IconUser, IconSettings } from "@/components/icons";

export function ProfilePage() {
  const { user } = useAuthStore();
  const [activeTab, setActiveTab] = useState<"profile" | "settings">("profile");
  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [saved, setSaved] = useState(false);

  async function handleProfileSave() {
    try {
      const res = await fetch("/api/auth/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: displayName, email }),
        credentials: "same-origin",
      });
      if (res.ok) {
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
      }
    } catch {}
  }

  async function handlePasswordChange() {
    try {
      const res = await fetch("/api/auth/password", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
        credentials: "same-origin",
      });
      if (res.ok) {
        setCurrentPassword("");
        setNewPassword("");
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
      }
    } catch {}
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center gap-4 mb-8">
          <div className="w-16 h-16 rounded-pill bg-btn-primary/20 flex items-center justify-center">
            <IconUser size={28} className="text-btn-primary" />
          </div>
          <div>
            <h1 className="text-2xl font-heading font-bold text-text-primary">
              {user?.display_name || user?.username}
            </h1>
            <p className="text-sm text-text-muted">
              {user?.role === "admin" ? "Administrator" : "User"} · @{user?.username}
            </p>
          </div>
        </div>

        {/* Tab switcher — pill shape */}
        <div className="flex gap-1 p-1 bg-bg-surface rounded-pill mb-6 w-fit">
          <button
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-pill transition-all duration-200 ${
              activeTab === "profile"
                ? "bg-btn-primary text-text-on-pastel"
                : "text-text-muted hover:text-text-primary"
            }`}
            onClick={() => setActiveTab("profile")}
          >
            <IconUser size={15} /> Profile
          </button>
          <button
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-pill transition-all duration-200 ${
              activeTab === "settings"
                ? "bg-btn-primary text-text-on-pastel"
                : "text-text-muted hover:text-text-primary"
            }`}
            onClick={() => setActiveTab("settings")}
          >
            <IconSettings size={15} /> Settings
          </button>
        </div>

        {saved && (
          <div className="mb-4 px-4 py-2.5 rounded-pill bg-status-success-fill/20 text-status-success-text text-sm text-center">
            Changes saved
          </div>
        )}

        {activeTab === "profile" ? (
          <div className="bg-bg-surface rounded-[20px] p-6 space-y-5">
            <h3 className="text-base font-heading-secondary font-semibold text-text-primary">Edit Profile</h3>

            <Input
              label="Display Name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Your display name"
            />

            <Input
              label="Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />

            <Input
              label="Username"
              value={user?.username || ""}
              disabled
              className="opacity-60"
            />

            <Button onClick={handleProfileSave} className="w-full">
              Save Profile
            </Button>

            <div className="pt-4 border-t border-border-subtle">
              <h3 className="text-base font-heading-secondary font-semibold text-text-primary mb-4">Change Password</h3>
              <div className="space-y-4">
                <Input
                  label="Current Password"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Enter current password"
                />
                <Input
                  label="New Password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Enter new password"
                />
                <Button
                  onClick={handlePasswordChange}
                  variant="secondary"
                  className="w-full"
                  disabled={!currentPassword || !newPassword}
                >
                  Update Password
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="bg-bg-surface rounded-[20px] p-6 space-y-5">
            <h3 className="text-base font-heading-secondary font-semibold text-text-primary">Preferences</h3>

            <SettingRow label="Theme" description="Choose your preferred appearance">
              <span className="text-sm text-text-muted">Use the toggle in the sidebar</span>
            </SettingRow>

            <SettingRow label="Chat Mode Default" description="Start new chats in this mode">
              <select className="bg-bg border border-border-subtle rounded-pill px-3 py-1.5 text-sm text-text-primary focus:border-btn-primary focus:outline-none">
                <option value="chat">Chat</option>
                <option value="code">Code</option>
              </select>
            </SettingRow>

            <SettingRow label="Message Sound" description="Play a sound for new messages">
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" className="sr-only peer" />
                <div className="w-10 h-5 bg-border-subtle peer-checked:bg-btn-primary rounded-pill transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-white after:rounded-pill after:w-4 after:h-4 after:transition-transform peer-checked:after:translate-x-5" />
              </label>
            </SettingRow>

            <SettingRow label="Compact Messages" description="Reduce spacing between messages">
              <label className="relative inline-flex items-center cursor-pointer">
                <input type="checkbox" className="sr-only peer" />
                <div className="w-10 h-5 bg-border-subtle peer-checked:bg-btn-primary rounded-pill transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-white after:rounded-pill after:w-4 after:h-4 after:transition-transform peer-checked:after:translate-x-5" />
              </label>
            </SettingRow>
          </div>
        )}
      </div>
    </div>
  );
}

function SettingRow({ label, description, children }: { label: string; description: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-border-subtle last:border-0">
      <div>
        <p className="text-sm font-medium text-text-primary">{label}</p>
        <p className="text-xs text-text-muted mt-0.5">{description}</p>
      </div>
      {children}
    </div>
  );
}
