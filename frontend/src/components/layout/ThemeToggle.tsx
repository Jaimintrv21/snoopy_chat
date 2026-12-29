import { useThemeStore } from "@/lib/theme";
import { IconMoon, IconSun } from "@/components/icons";

export function ThemeToggle() {
  const { theme, toggle } = useThemeStore();

  return (
    <button
      onClick={toggle}
      className="p-2 rounded-button text-text-muted hover:text-text-primary hover:bg-bg-surface transition-colors duration-200"
      aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
      title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
    >
      {theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
    </button>
  );
}
