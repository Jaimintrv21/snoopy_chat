import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "var(--bg-background)",
          surface: "var(--bg-surface)",
        },
        border: {
          subtle: "var(--border-subtle)",
        },
        text: {
          primary: "var(--text-primary)",
          muted: "var(--text-muted)",
          "on-pastel": "var(--text-on-pastel)",
        },
        btn: {
          primary: "var(--btn-primary-bg)",
          "primary-hover": "var(--btn-primary-hover)",
        },
        status: {
          "danger-text": "var(--status-danger-text)",
          "danger-fill": "var(--status-danger-fill)",
          "success-text": "var(--status-success-text)",
          "success-fill": "var(--status-success-fill)",
          "warning-text": "var(--status-warning-text)",
          "warning-fill": "var(--status-warning-fill)",
          "info-text": "var(--status-info-text)",
          "info-fill": "var(--status-info-fill)",
        },
        brand: {
          red: "var(--brand-accent-red)",
        },
      },
      fontFamily: {
        heading: ["var(--font-heading-primary)"],
        "heading-secondary": ["var(--font-heading-secondary)"],
        body: ["var(--font-body)"],
        chat: ["var(--font-chat)"],
        mono: ["var(--font-mono)"],
      },
      borderRadius: {
        bubble: "18px 18px 18px 4px",
        card: "14px",
        button: "10px",
        pill: "9999px",
      },
      transitionTimingFunction: {
        bell: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
      keyframes: {
        fadeIn: {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        slideUp: {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        dotBounce: {
          "0%, 80%, 100%": { opacity: "0.3", transform: "scale(0.8)" },
          "40%": { opacity: "1", transform: "scale(1.2)" },
        },
        slideIn: {
          from: { opacity: "0", transform: "translateX(100%)" },
          to: { opacity: "1", transform: "translateX(0)" },
        },
        slideOut: {
          from: { opacity: "1", transform: "translateX(0)" },
          to: { opacity: "0", transform: "translateX(100%)" },
        },
      },
      animation: {
        fadeIn: "fadeIn 0.2s ease-out",
        slideUp: "slideUp 0.25s cubic-bezier(0.22, 1, 0.36, 1)",
        slideIn: "slideIn 0.3s cubic-bezier(0.22, 1, 0.36, 1)",
        slideOut: "slideOut 0.3s cubic-bezier(0.22, 1, 0.36, 1) forwards",
      },
    },
  },
  plugins: [],
} satisfies Config;
