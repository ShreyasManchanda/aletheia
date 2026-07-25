import { Ticket, ChatCircle, GitBranch } from "@phosphor-icons/react";
import type { Icon as PhosphorIcon } from "@phosphor-icons/react";

export const sourceIcon = (source: string): PhosphorIcon => {
  switch (source) {
    case "jira":    return Ticket;
    case "slack":   return ChatCircle;
    case "github":  return GitBranch;
    default:        return ChatCircle;
  }
};