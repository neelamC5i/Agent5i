"use client";

/**
 * Planner API client.
 * Uses agent5i's auth (cookie-based access-token).
 */

import { API_BASE_URL } from "./endpoints";
import { cookieUtils } from "@/lib/cookieUtils";

export const API_URL = API_BASE_URL;

export interface ApiError extends Error {
  status?: number;
  details?: any;
}

function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return cookieUtils.get("access-token") || null;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  accessToken?: string | null,
): Promise<T> {
  const url = `${API_URL}${path}`;
  const token = accessToken ?? getAccessToken();

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(url, { ...options, headers });

  if (!response.ok) {
    const error: ApiError = new Error("API request failed");
    error.status = response.status;
    try {
      error.details = await response.json();
    } catch {
      error.details = await response.text();
    }
    throw error;
  }

  if (response.status === 204) {
    return undefined as unknown as T;
  }

  return (await response.json()) as T;
}
