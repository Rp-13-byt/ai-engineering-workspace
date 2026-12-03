"use client";

import { useMutation } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { AgentVerifyRequest } from "@/types/api";

export function useVerifyAgentPatchesMutation() {
  return useMutation({
    mutationFn: (payload: AgentVerifyRequest) => api.verifyAgentPatches(payload)
  });
}
