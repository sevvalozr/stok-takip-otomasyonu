"use client";

import { type UseQueryResult, useQuery } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";
import { api, type Schemas, unwrap } from "./api/client";
import { getStatus, type SessionStatus, subscribe } from "./api/session";

export type Me = Schemas["MeResponse"];

export function useSessionStatus(): SessionStatus {
  return useSyncExternalStore(subscribe, getStatus, () => "unknown");
}

export function useMe(): UseQueryResult<Me> {
  const signedIn = useSessionStatus() === "signed-in";
  return useQuery({
    queryKey: ["me"],
    enabled: signedIn,
    queryFn: ({ signal }) => unwrap(api.GET("/auth/me", { signal })),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export function canEditStock(me: Me | undefined): boolean {
  return me?.role === "Admin" || me?.role === "Depo_Sorumlusu";
}

export function canDeleteProducts(me: Me | undefined): boolean {
  return me?.role === "Admin";
}
