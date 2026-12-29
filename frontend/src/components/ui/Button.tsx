import { type ButtonHTMLAttributes, type ReactNode } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md" | "lg";
  children: ReactNode;
}

const base = "inline-flex items-center justify-center font-medium transition-all duration-200 ease-bell disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2";

const variants = {
  primary: "bg-btn-primary text-text-on-pastel hover:bg-btn-primary-hover active:scale-[0.97]",
  secondary: "bg-bg-surface border border-border-subtle text-text-primary hover:bg-border-subtle/30 active:scale-[0.97]",
  danger: "bg-status-danger-fill text-text-on-pastel hover:opacity-90 active:scale-[0.97]",
  ghost: "bg-transparent text-text-muted hover:text-text-primary hover:bg-bg-surface active:scale-[0.97]",
};

const sizes = {
  sm: "h-8 px-3 text-xs rounded-pill gap-1.5",
  md: "h-10 px-4 text-sm rounded-pill gap-2",
  lg: "h-12 px-6 text-base rounded-pill gap-2.5",
};

export function Button({ variant = "primary", size = "md", className = "", children, ...props }: ButtonProps) {
  return (
    <button className={`${base} ${variants[variant]} ${sizes[size]} ${className}`} {...props}>
      {children}
    </button>
  );
}
