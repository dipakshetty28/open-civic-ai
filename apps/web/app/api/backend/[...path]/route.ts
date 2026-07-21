import { NextRequest, NextResponse } from "next/server";
import { accessToken } from "@/lib/auth";
import { env } from "@/lib/env";

async function proxy(request:NextRequest,context:{params:Promise<{path:string[]}>}){
  const token=await accessToken(); if(!token)return NextResponse.json({title:"Authentication required",detail:"Sign in again"},{status:401});
  const {path}=await context.params; const target=new URL(`/${path.join("/")}`,env.apiBaseUrl); target.search=request.nextUrl.search;
  const body=["GET","HEAD"].includes(request.method)?undefined:await request.arrayBuffer();
  const response=await fetch(target,{method:request.method,headers:{authorization:`Bearer ${token}`,"content-type":request.headers.get("content-type")??"application/json","x-correlation-id":request.headers.get("x-correlation-id")??crypto.randomUUID()},body,redirect:"manual",cache:"no-store"});
  return new NextResponse(response.body,{status:response.status,headers:{"content-type":response.headers.get("content-type")??"application/json","x-correlation-id":response.headers.get("x-correlation-id")??""}});
}
export const GET=proxy;export const POST=proxy;export const PUT=proxy;export const PATCH=proxy;export const DELETE=proxy;
