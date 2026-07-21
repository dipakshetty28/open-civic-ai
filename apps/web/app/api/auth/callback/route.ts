import { NextRequest, NextResponse } from "next/server";
import { cookies } from "next/headers";
import { ACCESS_COOKIE, STATE_COOKIE, VERIFIER_COOKIE } from "@/lib/auth";
import { env, requireOidcConfig } from "@/lib/env";

export async function GET(request: NextRequest) {
  const code=request.nextUrl.searchParams.get("code"); const state=request.nextUrl.searchParams.get("state"); const jar=await cookies();
  const expected=jar.get(STATE_COOKIE)?.value; const verifier=jar.get(VERIFIER_COOKIE)?.value;
  if(!code||!state||!expected||state!==expected||!verifier) return NextResponse.redirect(new URL("/?error=oauth_state",request.url));
  const {domain,clientId}=requireOidcConfig();
  const response=await fetch(`${domain}/oauth2/token`,{method:"POST",headers:{"content-type":"application/x-www-form-urlencoded"},body:new URLSearchParams({grant_type:"authorization_code",client_id:clientId,code,redirect_uri:env.cognitoRedirectUri,code_verifier:verifier})});
  if(!response.ok) return NextResponse.redirect(new URL("/?error=oauth_exchange",request.url));
  const token=await response.json() as {access_token:string;expires_in:number};
  jar.set(ACCESS_COOKIE,token.access_token,{httpOnly:true,secure:true,sameSite:"lax",path:"/",maxAge:Math.min(token.expires_in,3600)});
  jar.delete(STATE_COOKIE);jar.delete(VERIFIER_COOKIE);
  return NextResponse.redirect(new URL("/dashboard",request.url));
}
