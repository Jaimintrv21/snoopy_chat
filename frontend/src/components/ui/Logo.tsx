interface LogoProps {
  size?: "sm" | "md" | "lg";
  showText?: boolean;
}

export function Logo({ size = "md", showText = true }: LogoProps) {
  const sizes = { sm: 28, md: 36, lg: 48 };
  const textSizes = { sm: "text-sm", md: "text-lg", lg: "text-2xl" };
  const s = sizes[size];

  return (
    <div className="flex items-center gap-2">
      <svg
        width={s}
        height={s}
        viewBox="0 0 256 256"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <g stroke="var(--text-primary)" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
          <path
            d="M74 118 C62 118 54 108 58 96 C62 84 78 82 92 84 C98 62 122 52 146 58 C170 64 182 88 176 114 C172 132 158 144 142 148 L146 184 L104 184 L108 146 C92 142 82 130 74 118 Z"
            fill="var(--bg-surface)"
          />
          <ellipse cx="58" cy="96" rx="8" ry="6" fill="var(--text-primary)" />
          <path
            d="M148 86 C164 88 174 108 168 130 C162 146 146 146 142 130 C138 112 140 94 148 86 Z"
            fill="var(--text-primary)"
          />
          <path d="M107 148 L143 148" stroke="var(--brand-accent-red)" strokeWidth="8" />
          <line x1="108" y1="88" x2="108" y2="96" />
          <path d="M84 116 C96 124 112 120 118 110" />
          <path
            d="M196 52 L200 62 L210 66 L200 70 L196 80 L192 70 L182 66 L192 62 Z"
            fill="var(--btn-primary-bg)"
            strokeWidth="4"
          />
        </g>
      </svg>
      {showText && (
        <span className={`font-heading font-bold tracking-tight ${textSizes[size]}`}>
          Snoopy Chat
        </span>
      )}
    </div>
  );
}
