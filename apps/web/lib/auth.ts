import { cookies } from "next/headers";

export const ACCESS_COOKIE = "oca_access";
export const STATE_COOKIE = "oca_oauth_state";
export const VERIFIER_COOKIE = "oca_oauth_verifier";

export async function accessToken(): Promise<string | null> {
  return (await cookies()).get(ACCESS_COOKIE)?.value ?? null;
}
