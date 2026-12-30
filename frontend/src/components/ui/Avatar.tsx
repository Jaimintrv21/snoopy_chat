import { useState } from "react";

interface AvatarProps {
  userId?: string;
  username?: string;
  avatarUrl?: string;
  size?: number;
  className?: string;
}

function getInitials(username: string): string {
  return username.slice(0, 2).toUpperCase();
}

function hashHue(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash);
  }
  return Math.abs(hash) % 360;
}

export function Avatar({ userId, username = "", avatarUrl, size = 32, className = "" }: AvatarProps) {
  const [imgError, setImgError] = useState(false);
  const src = avatarUrl || (userId ? `/api/auth/avatar/${userId}` : "");
  const hue = hashHue(userId || username);

  if (src && !imgError) {
    return (
      <img
        src={src}
        alt={username}
        width={size}
        height={size}
        className={`rounded-full object-cover shrink-0 ${className}`}
        style={{ width: size, height: size }}
        onError={() => setImgError(true)}
      />
    );
  }

  return (
    <div
      className={`rounded-full flex items-center justify-center shrink-0 font-heading font-bold text-white select-none ${className}`}
      style={{
        width: size,
        height: size,
        fontSize: size * 0.4,
        background: `hsl(${hue}, 45%, 55%)`,
      }}
    >
      {getInitials(username || "?")}
    </div>
  );
}
