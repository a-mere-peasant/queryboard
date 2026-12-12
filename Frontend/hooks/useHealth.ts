"use client";

import { useQuery } from "@tanstack/react-query";

import { getReadiness } from "@/lib/api-client";

export function useHealth() {
  return useQuery({
    queryKey: ["readiness"],
    queryFn: getReadiness,
    refetchInterval: 60_000,
    retry: false,
    staleTime: 15_000,
  });
}
