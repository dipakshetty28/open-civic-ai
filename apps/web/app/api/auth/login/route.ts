import { NextResponse } from "next/server";
import { cookies } from "next/headers";
import { createHash, randomBytes } from "crypto";
import { env, requireOidcConfig } from "@/lib/env";
import { STATE_COOKIE, VERIFIER_COOKIE } from "@/lib/auth";

function b64url(value: Buffer) { return value.toString("base64url"); }

export async function GET() {
  if (env.appEnv === "local" || env.appEnv === "test") return NextResponse.redirect(new URL("/api/auth/dev", env.cognitoRedirectUri));
  const { domain, clientId } = requireOidcConfig();
  const state=b64url(randomBytes(24)); const verifier=b64url(randomBytes(48)); const challenge=b64url(createHash("sha256").update(verifier).digest());
  const jar=await cookies();
  jar.set(STATE_COOKIE,state,{httpOnly:true,secure:true,sameSite:"lax",path:"/",maxAge:600});
  jar.set(VERIFIER_COOKIE,verifier,{httpOnly:true,secure:true,sameSite:"lax",path:"/",maxAge:600});
  const url=new URL(`${domain}/oauth2/authorize`);
  url.search=new URLSearchParams({response_type:"code",client_id:clientId,redirect_uri:env.cognitoRedirectUri,scope:"openid email profile",state,code_challenge:challenge,code_challenge_method:"S256"}).toString();
  return NextResponse.redirect(url);
}
