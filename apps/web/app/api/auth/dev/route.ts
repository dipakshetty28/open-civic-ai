import { NextRequest, NextResponse } from "next/server";
import { cookies } from "next/headers";
import { ACCESS_COOKIE } from "@/lib/auth";
import { env } from "@/lib/env";

export async function GET(request:NextRequest){
  if(!["local","test"].includes(env.appEnv)) return new NextResponse("Not found",{status:404});
  (await cookies()).set(ACCESS_COOKIE,env.devToken,{httpOnly:true,secure:false,sameSite:"lax",path:"/",maxAge:3600});
  return NextResponse.redirect(new URL("/dashboard",request.url));
}
