"use client";

import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import type { ReactElement } from "react";
import { Button } from "@/components/ui/button";
import { countLabel, unreadQuery } from "@/lib/notifications";

export function NotificationButton({ onClick }: { onClick: () => void }): ReactElement {
  const { data } = useQuery(unreadQuery);
  const count = (data?.items.length ?? 0) + (data?.next_cursor ? 1 : 0);
  return (
    <Button
      variant="ghost"
      size="icon-lg"
      className="relative"
      aria-label={count > 0 ? `Bildirimler, ${countLabel(count)} okunmamış` : "Bildirimler"}
      onClick={onClick}
    >
      <Bell aria-hidden />
      {count > 0 && (
        <span
          aria-hidden
          className="absolute top-0 right-0 min-w-4.5 rounded-full bg-destructive px-1 text-center font-medium text-[0.6875rem] text-background leading-4.5"
        >
          {countLabel(count)}
        </span>
      )}
    </Button>
  );
}
