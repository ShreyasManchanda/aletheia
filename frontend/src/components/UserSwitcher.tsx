import { useState } from "react";
import { useStore, availableDemoUsers } from "../store/useStore";
import { toast } from "./ui/Toast";
import * as DropdownMenu from "@/components/ui/dropdown-menu";
import { Avatar } from "./Avatar";

export function UserSwitcher() {
  const demoMode = useStore((s) => s.demoMode);
  const userId = useStore((s) => s.userId);
  const setDemoUser = useStore((s) => s.setDemoUser);
  const [open, setOpen] = useState(false);

  if (!demoMode) return null;

  return (
    <DropdownMenu.DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenu.DropdownMenuTrigger
        className="user-identity-unit flex items-center gap-2 rounded-card py-1 pl-1 pr-2 text-sm"
        data-cursor="hover"
        style={{ fontFamily: "var(--font-sans)" }}
      >
        <Avatar userId={userId ?? "—"} />
        {userId}
      </DropdownMenu.DropdownMenuTrigger>

      <DropdownMenu.DropdownMenuContent
        align="end"
        className="rounded-panel border border-border bg-surface py-1 shadow-md"
        style={{ zIndex: "var(--z-dropdown)" }}
      >
        {availableDemoUsers().map((u) => (
          <DropdownMenu.DropdownMenuItem
            key={u}
            onClick={() => {
              setDemoUser(u);
              setOpen(false);
              toast(`Now viewing as ${u} — RBAC and visible sources updated.`);
            }}
            className={`cursor-pointer px-3 py-1.5 text-sm hoverFine:bg-surface-2 ${
              u === userId ? "text-brand font-medium" : "text-primary"
            }`}
            style={{ fontFamily: "var(--font-sans)" }}
            data-cursor="hover"
          >
            {u}
          </DropdownMenu.DropdownMenuItem>
        ))}
      </DropdownMenu.DropdownMenuContent>
    </DropdownMenu.DropdownMenu>
  );
}
