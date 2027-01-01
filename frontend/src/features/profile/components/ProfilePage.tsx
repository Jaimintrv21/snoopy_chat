import { useState, useRef } from "react";
import { useAuthStore } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Avatar } from "@/components/ui/Avatar";
import { IconUser, IconSettings, IconDownload, IconUpload, IconCamera, IconShield } from "@/components/icons";

const SNOOPY_AVATARS = [
  "/images/stickers/sticker-01-mascot-walkie.png",
  "/images/stickers/sticker-02-offline-badge.png",
  "/images/stickers/sticker-03-no-wifi-badge.png",
  "/images/stickers/sticker-04-local-ai-badge.png",
  "/images/snoopy-logo-transparent-512.png",
  "/images/mascot/snoopy-chatbot-mascot-clean.png",
];

export function ProfilePage() {
  const { user, checkAuth } = useAuthStore();
  const [activeTab, setActiveTab] = useState<"profile" | "settings" | "privacy">("profile");
  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [saved, setSaved] = useState(false);
  const [selectedAvatar, setSelectedAvatar] = useState(user?.avatar || (user?.settings?.avatar ? String(user.settings.avatar) : ""));
  const [uploading, setUploading] = useState(false);
  const [avatarKey, setAvatarKey] = useState(0);
  const avatarInputRef = useRef<HTMLInputElement>(null);

  async function handleAvatarUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("avatar", file);
      const res = await fetch("/api/auth/avatar", {
        method: "POST",
        body: formData,
        credentials: "same-origin",
      });
      if (res.ok) {
        setSelectedAvatar("");
        setAvatarKey((k) => k + 1);
        await checkAuth();
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
      }
    } catch {}
    setUploading(false);
    if (avatarInputRef.current) avatarInputRef.current.value = "";
  }

  async function handleAvatarDelete() {
    try {
      await fetch("/api/auth/avatar", { method: "DELETE", credentials: "same-origin" });
      setSelectedAvatar("");
      setAvatarKey((k) => k + 1);
      await checkAuth();
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {}
  }

  async function handleProfileSave() {
    try {
      const res = await fetch("/api/auth/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: displayName, email, avatar: selectedAvatar || undefined }),
        credentials: "same-origin",
      });
      if (res.ok) { await checkAuth(); setSaved(true); setTimeout(() => setSaved(false), 2000); }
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
      if (res.ok) { setCurrentPassword(""); setNewPassword(""); setSaved(true); setTimeout(() => setSaved(false), 2000); }
    } catch {}
  }

  function handleExportSettings() {
    const data = {
      display_name: displayName,
      email,
      avatar: selectedAvatar,
      theme: localStorage.getItem("snoopy_theme") || "dark",
      exported_at: new Date().toISOString(),
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `snoopy-settings-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function handleImportSettings() {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".json";
    input.onchange = async (e) => {
      const file = (e.target as HTMLInputElement).files?.[0];
      if (!file) return;
      try {
        const text = await file.text();
        const data = JSON.parse(text);
        if (data.display_name) setDisplayName(data.display_name);
        if (data.email) setEmail(data.email);
        if (data.avatar) setSelectedAvatar(data.avatar);
        if (data.theme) {
          localStorage.setItem("snoopy_theme", data.theme);
          document.documentElement.setAttribute("data-theme", data.theme);
        }
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
      } catch {
        alert("Invalid settings file");
      }
    };
    input.click();
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center gap-4 mb-8">
          <div className="relative group">
            <Avatar
              key={avatarKey}
              userId={user?.id}
              username={user?.username || ""}
              avatarUrl={selectedAvatar || undefined}
              size={64}
              cacheBust={avatarKey}
            />
            <button
              onClick={() => avatarInputRef.current?.click()}
              className="absolute inset-0 rounded-full bg-black/40 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity"
            >
              <IconCamera size={20} className="text-white" />
            </button>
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

        {/* Tab switcher */}
        <div className="flex gap-1 p-1 bg-bg-surface rounded-pill mb-6 w-fit">
          <button
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-pill transition-all duration-200 ${
              activeTab === "profile" ? "bg-btn-primary text-text-on-pastel" : "text-text-muted hover:text-text-primary"
            }`}
            onClick={() => setActiveTab("profile")}
          >
            <IconUser size={15} /> Profile
          </button>
          <button
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-pill transition-all duration-200 ${
              activeTab === "settings" ? "bg-btn-primary text-text-on-pastel" : "text-text-muted hover:text-text-primary"
            }`}
            onClick={() => setActiveTab("settings")}
          >
            <IconSettings size={15} /> Settings
          </button>
          <button
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-pill transition-all duration-200 ${
              activeTab === "privacy" ? "bg-btn-primary text-text-on-pastel" : "text-text-muted hover:text-text-primary"
            }`}
            onClick={() => setActiveTab("privacy")}
          >
            <IconShield size={15} /> Privacy
          </button>
        </div>

        {saved && (
          <div className="mb-4 px-4 py-2.5 rounded-pill bg-status-success-fill/20 text-status-success-text text-sm text-center animate-fadeIn">
            Changes saved
          </div>
        )}

        {activeTab === "profile" ? (
          <div className="bg-bg-surface rounded-[20px] p-6 space-y-5">
            <h3 className="text-base font-heading-secondary font-semibold text-text-primary">Edit Profile</h3>

            {/* Avatar picker */}
            <div>
              <p className="text-sm font-medium text-text-primary mb-2">Profile Picture</p>
              <input
                ref={avatarInputRef}
                type="file"
                accept="image/jpeg,image/png,image/gif,image/webp"
                onChange={handleAvatarUpload}
                className="hidden"
              />
              <div className="flex flex-wrap gap-3 items-center">
                {/* Custom upload button */}
                <button
                  onClick={() => avatarInputRef.current?.click()}
                  disabled={uploading}
                  className="w-14 h-14 rounded-full border-2 border-dashed border-border-subtle hover:border-btn-primary flex items-center justify-center transition-all text-text-muted hover:text-btn-primary"
                  title="Upload custom photo"
                >
                  {uploading ? (
                    <span className="w-4 h-4 border-2 border-btn-primary/40 border-t-btn-primary rounded-full animate-spin" />
                  ) : (
                    <IconCamera size={18} />
                  )}
                </button>

                {/* Default illustrations */}
                {SNOOPY_AVATARS.map((src) => (
                  <button
                    key={src}
                    onClick={() => setSelectedAvatar(selectedAvatar === src ? "" : src)}
                    className={`w-14 h-14 rounded-full overflow-hidden border-2 transition-all duration-200 ${
                      selectedAvatar === src ? "border-btn-primary scale-110" : "border-transparent hover:border-border-subtle"
                    }`}
                  >
                    <img src={src} alt="" className="w-full h-full object-cover" />
                  </button>
                ))}

                {/* Reset to default */}
                {selectedAvatar && (
                  <button
                    onClick={() => { setSelectedAvatar(""); handleAvatarDelete(); }}
                    className="text-xs text-text-muted hover:text-status-danger-text transition-colors px-2"
                  >
                    Reset
                  </button>
                )}
              </div>
              <p className="text-xs text-text-muted mt-2">JPG, PNG, GIF, or WebP — max 2 MB</p>
            </div>

            <Input label="Display Name" value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="Your display name" />
            <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
            <Input label="Username" value={user?.username || ""} disabled className="opacity-60" />
            <Button onClick={handleProfileSave} className="w-full">Save Profile</Button>

            <div className="pt-4 border-t border-border-subtle">
              <h3 className="text-base font-heading-secondary font-semibold text-text-primary mb-4">Change Password</h3>
              <div className="space-y-4">
                <Input label="Current Password" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Enter current password" />
                <Input label="New Password" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Enter new password" />
                <Button onClick={handlePasswordChange} variant="secondary" className="w-full" disabled={!currentPassword || !newPassword}>
                  Update Password
                </Button>
              </div>
            </div>
          </div>
        ) : activeTab === "settings" ? (
          <div className="bg-bg-surface rounded-[20px] p-6 space-y-5">
            <h3 className="text-base font-heading-secondary font-semibold text-text-primary">Preferences</h3>

            <SettingRow label="Chat Mode Default" description="Start new chats in this mode">
              <select className="bg-bg border border-border-subtle rounded-pill px-3 py-1.5 text-sm text-text-primary focus:border-btn-primary focus:outline-none">
                <option value="chat">Chat</option>
                <option value="code">Code</option>
                <option value="agent">Coding Agent</option>
              </select>
            </SettingRow>

            <SettingRow label="Message Sound" description="Play a sound for new messages">
              <ToggleSwitch />
            </SettingRow>

            <SettingRow label="Compact Messages" description="Reduce spacing between messages">
              <ToggleSwitch />
            </SettingRow>

            {/* Export / Import */}
            <div className="pt-4 border-t border-border-subtle">
              <h3 className="text-base font-heading-secondary font-semibold text-text-primary mb-4">Data</h3>
              <div className="flex gap-3">
                <button
                  onClick={handleExportSettings}
                  className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-pill bg-bg border border-border-subtle text-text-primary hover:bg-bg-surface transition-colors"
                >
                  <IconDownload size={16} /> Export Settings
                </button>
                <button
                  onClick={handleImportSettings}
                  className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-pill bg-bg border border-border-subtle text-text-primary hover:bg-bg-surface transition-colors"
                >
                  <IconUpload size={16} /> Import Settings
                </button>
              </div>
            </div>

            <div className="mt-4 p-4 rounded-[16px] bg-bg border border-border-subtle">
              <h4 className="text-xs font-heading-secondary font-semibold text-text-muted mb-2">Privacy Notice</h4>
              <p className="text-xs text-text-muted leading-relaxed">
                The administrator can see: your username, name, email, role, account status,
                sign-in times, active time, number of chats and messages, mode split, and models used.
                The administrator cannot see: your passwords, chat content, memory content, or files.
              </p>
            </div>
          </div>
        ) : activeTab === "privacy" ? (
          <PrivacyPolicyPage />
        ) : null}
      </div>
    </div>
  );
}

function PrivacyPolicyPage() {
  return (
    <div className="bg-bg-surface rounded-[20px] p-6 space-y-6">
      <div>
        <h3 className="text-lg font-heading font-bold text-text-primary">Privacy Policy</h3>
        <p className="text-xs text-text-muted mt-1">Last updated: December 2026</p>
      </div>

      <PolicySection title="1. Overview">
        Snoopy Chat is an offline-first, locally hosted AI chat application designed for home and private network use.
        All data processing occurs entirely on your local machine and network. No data is transmitted to external
        servers, cloud services, or third parties.
      </PolicySection>

      <PolicySection title="2. Data We Collect">
        <ul className="list-disc pl-5 space-y-1.5 mt-2">
          <li>Account information: username, display name, email address, and role</li>
          <li>Authentication data: securely hashed passwords (never stored in plain text)</li>
          <li>Chat messages and conversation history (stored locally in MongoDB)</li>
          <li>Memory and knowledge graph data (stored locally in Neo4j)</li>
          <li>Usage analytics: message counts, model usage, session times</li>
          <li>Profile pictures you upload</li>
          <li>Application logs for debugging and system health</li>
        </ul>
      </PolicySection>

      <PolicySection title="3. Data Storage">
        All data is stored locally on the host machine running Snoopy Chat. Databases (MongoDB, Neo4j)
        run on your local network. Chat content, memories, and files never leave your machine. Backups
        are stored in the local <code className="text-xs bg-bg px-1.5 py-0.5 rounded-[6px] font-mono">data/</code> directory.
      </PolicySection>

      <PolicySection title="4. AI Processing">
        AI model inference runs entirely on your local hardware using Ollama. No prompts, messages,
        or responses are sent to external AI services. Models are downloaded once and run offline.
        Connected helper PCs process requests on your local network only.
      </PolicySection>

      <PolicySection title="5. What the Administrator Can See">
        <ul className="list-disc pl-5 space-y-1.5 mt-2">
          <li>Your username, display name, email, role, and account status</li>
          <li>Sign-in times and approximate active time</li>
          <li>Number of chats, messages, mode split, and models used</li>
          <li>System logs (errors, warnings, component health)</li>
        </ul>
      </PolicySection>

      <PolicySection title="6. What the Administrator Cannot See">
        <ul className="list-disc pl-5 space-y-1.5 mt-2">
          <li>Your passwords (hashed and salted)</li>
          <li>Your chat message content or conversation history</li>
          <li>Your memory or knowledge graph content</li>
          <li>Your uploaded files or documents</li>
        </ul>
      </PolicySection>

      <PolicySection title="7. Data Sharing">
        Snoopy Chat does not share any data with third parties. There are no analytics trackers,
        advertising networks, or external telemetry. The application enforces a strict Content Security
        Policy (CSP) that blocks all external connections.
      </PolicySection>

      <PolicySection title="8. Data Retention & Deletion">
        Your data is retained as long as your account exists. You can delete individual chats at any time.
        An administrator can delete your account, which removes all associated data. Backups may retain
        data until manually purged.
      </PolicySection>

      <PolicySection title="9. Security">
        Authentication uses JWT tokens with secure HTTP-only cookies. Passwords are hashed using bcrypt.
        All communication stays within your local network. No ports are exposed to the public internet
        by default.
      </PolicySection>

      <PolicySection title="10. Contact">
        For questions or concerns about your data, contact the system administrator of your Snoopy Chat instance.
      </PolicySection>
    </div>
  );
}

function PolicySection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="border-b border-border-subtle pb-4 last:border-0 last:pb-0">
      <h4 className="text-sm font-heading font-semibold text-text-primary mb-2">{title}</h4>
      <div className="text-sm text-text-muted leading-relaxed">{children}</div>
    </div>
  );
}

function ToggleSwitch() {
  return (
    <label className="relative inline-flex items-center cursor-pointer">
      <input type="checkbox" className="sr-only peer" />
      <div className="w-10 h-5 bg-border-subtle peer-checked:bg-btn-primary rounded-pill transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-white after:rounded-pill after:w-4 after:h-4 after:transition-transform peer-checked:after:translate-x-5" />
    </label>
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
