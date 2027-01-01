import { useState } from "react";

interface AvatarProps {
  userId?: string;
  username?: string;
  avatarUrl?: string;
  size?: number;
  className?: string;
  cacheBust?: number;
}

function getInitials(username: string): string {
  return username.slice(0, 2).toUpperCase();
}

function hashCode(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = str.charCodeAt(i) + ((hash << 5) - hash);
  }
  return Math.abs(hash);
}

const GRADIENT_PAIRS = [
  ["#FF6B6B", "#EE5A24"],
  ["#7C5CFC", "#A855F7"],
  ["#3B82F6", "#06B6D4"],
  ["#10B981", "#34D399"],
  ["#F59E0B", "#F97316"],
  ["#EC4899", "#F43F5E"],
  ["#8B5CF6", "#6366F1"],
  ["#14B8A6", "#059669"],
  ["#E11D48", "#DB2777"],
  ["#2563EB", "#7C3AED"],
];

export function Avatar({ userId, username = "", avatarUrl, size = 32, className = "", cacheBust }: AvatarProps) {
  const [imgError, setImgError] = useState(false);
  const base = avatarUrl || (userId ? `/api/auth/avatar/${userId}` : "");
  const src = base && cacheBust ? `${base}${base.includes("?") ? "&" : "?"}v=${cacheBust}` : base;
  const hash = hashCode(userId || username);
  const gradientPair = GRADIENT_PAIRS[hash % GRADIENT_PAIRS.length]!;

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
        fontSize: size * 0.38,
        background: `linear-gradient(135deg, ${gradientPair[0]}, ${gradientPair[1]})`,
      }}
    >
      {getInitials(username || "?")}
    </div>
  );
}
