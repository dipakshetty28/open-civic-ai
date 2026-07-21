import { NextRequest, NextResponse } from "next/server";
import { cookies } from "next/headers";
import { ACCESS_COOKIE } from "@/lib/auth";
import { env } from "@/lib/env";

export async function GET(request:NextRequest){
  (await cookies()).delete(ACCESS_COOKIE);
  if(env.appEnv!=="local"&&env.cognitoDomain&&env.cognitoClientId){const url=new URL(`${env.cognitoDomain.replace(/\/$/,"")}/logout`);url.search=new URLSearchParams({client_id:env.cognitoClientId,logout_uri:env.cognitoLogoutUri}).toString();return NextResponse.redirect(url)}
  return NextResponse.redirect(new URL("/",request.url));
}
