import { useEffect, useState } from "react";
import { Sun, Moon, List, Sidebar } from "@phosphor-icons/react";
import { useStore } from "../store/useStore";
import { UserSwitcher } from "./UserSwitcher";
import { Avatar } from "./Avatar";

interface Props {
  onToggleLeftRail: () => void;
  onToggleRightSidebar: () => void;
}

export function FloatingHeader({ onToggleLeftRail, onToggleRightSidebar }: Props) {
  const theme = useStore((s) => s.theme);
  const toggleTheme = useStore((s) => s.toggleTheme);
  const userId = useStore((s) => s.userId);
  const demoMode = useStore((s) => s.demoMode);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <>
      <header
        className="sticky top-0 z-sticky transition-[background,border-color] duration-200"
        role="banner"
        style={{
          background: scrolled ? "var(--bg-page)" : "transparent",
          borderBottom: scrolled ? "1px solid var(--border)" : "1px solid transparent",
        }}
      >
        <div className="flex items-center justify-between px-6 py-3">
          {/* Left: hamburger + wordmark */}
          <div className="flex items-center gap-3">
            <button
              onClick={onToggleLeftRail}
              aria-label="Toggle left rail (Cmd+Backslash)"
              className="flex h-11 w-11 items-center justify-center rounded-card text-secondary hoverFine:bg-surface-2"
              data-cursor="hover"
            >
              <List size={18} aria-hidden="true" weight="bold" />
            </button>
            <a
              href="/chat"
              className="text-lg text-brand"
              style={{ fontFamily: "var(--font-serif)" }}
              data-cursor="hover"
            >
              Aletheia
            </a>
          </div>

          {/* Right: sidebar toggle + identity + theme — receded cluster */}
          <div className="header-right-cluster flex items-center gap-5">
            <button
              onClick={onToggleRightSidebar}
              aria-label="Toggle data sources panel (Cmd+.)"
              className="flex h-11 w-11 items-center justify-center rounded-card"
              data-cursor="hover"
            >
              <Sidebar size={18} aria-hidden="true" weight="bold" />
            </button>
            {demoMode ? (
              <UserSwitcher />
            ) : (
              <Avatar userId={userId ?? "—"} />
            )}
            <button
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="flex h-11 w-11 items-center justify-center rounded-card"
              data-cursor="hover"
            >
              {theme === "dark" ? (
                <Sun size={20} aria-hidden="true" weight="bold" />
              ) : (
                <Moon size={20} aria-hidden="true" weight="bold" />
              )}
            </button>
          </div>
        </div>
      </header>
    </>
  );
}
