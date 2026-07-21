import { NextRequest, NextResponse } from "next/server";
import { ACCESS_COOKIE } from "./lib/auth";
export function proxy(request:NextRequest){if(!request.cookies.has(ACCESS_COOKIE)){const url=new URL("/",request.url);url.searchParams.set("returnTo",request.nextUrl.pathname);return NextResponse.redirect(url)}return NextResponse.next()}
export const config={matcher:["/dashboard/:path*"]};
