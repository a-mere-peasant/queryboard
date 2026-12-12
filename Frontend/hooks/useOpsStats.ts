"use client";

import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "@/lib/api-client";
import type { OpsStats } from "@/types/api";

export function useOpsStats(enabled: boolean) {
  return useQuery({
    queryKey: ["ops-stats"],
    queryFn: () => apiRequest<OpsStats>("/v1/ops/stats"),
    enabled,
    staleTime: 5_000,
    refetchOnMount: "always",
  });
}
