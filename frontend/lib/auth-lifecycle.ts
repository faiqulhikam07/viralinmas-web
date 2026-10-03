import { API_BASE_URL, ApiResponse } from "@/lib/api";

async function authRequest<T>(
  path: string,
  init: RequestInit,
): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(error?.detail ?? `Request failed (${response.status})`);
  }

  return response.json();
}

export function requestOwnerEmailVerification(
  email: string,
  ownerPassword: string,
) {
  return authRequest<{ message: string }>(
    "/auth/owner-email/request-verification",
    {
      method: "POST",
      body: JSON.stringify({
        email,
        owner_password: ownerPassword,
      }),
    },
  );
}

export function verifyOwnerEmail(token: string) {
  return authRequest<{ message: string }>("/auth/owner-email/verify", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export function requestPasswordReset(email: string) {
  return authRequest<{ message: string }>("/auth/password-reset/request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export function confirmPasswordReset(token: string, newPassword: string) {
  return authRequest<{ message: string }>("/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify({
      token,
      new_password: newPassword,
    }),
  });
}
