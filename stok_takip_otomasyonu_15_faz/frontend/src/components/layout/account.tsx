"use client";

import { useMutation } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { type ReactElement, useId } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ThemeSwitch } from "@/components/ux/theme-switch";
import { errorMessage } from "@/lib/api/errors";
import { signOut } from "@/lib/api/session";
import { type Me, useMe } from "@/lib/use-session";

const ROLES: Record<Me["role"], string> = {
  Admin: "Yönetici",
  Depo_Sorumlusu: "Depo sorumlusu",
  Analist: "Analist",
};

export function Account(): ReactElement {
  const { data: me } = useMe();
  const logout = useMutation({
    mutationFn: signOut,
    onError: (error) => toast.error(errorMessage(error)),
  });
  return (
    <div className="grid gap-2 border-t pt-3">
      {me ? (
        <div className="px-3 text-sm">
          <p className="truncate" title={me.email}>
            {me.email}
          </p>
          <p className="text-muted-foreground text-xs">{ROLES[me.role]}</p>
        </div>
      ) : (
        <Skeleton className="mx-3 h-9" />
      )}
      <ThemeSwitch name={useId()} />
      <Button
        variant="ghost"
        size="lg"
        className="min-h-11 justify-start gap-3 px-3 font-normal"
        disabled={logout.isPending}
        onClick={() => logout.mutate()}
      >
        <LogOut aria-hidden />
        Çıkış yap
      </Button>
    </div>
  );
}
