"use client";
import { FormEvent, useState } from "react";

export function JsonForm({ endpoint, method="POST", children, transform, onSuccess }: { endpoint: string; method?: string; children: React.ReactNode; transform: (form: FormData) => unknown; onSuccess?: (value: unknown) => void }) {
  const [state, setState] = useState<{loading:boolean;error?:string;success?:string}>({loading:false});
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setState({loading:true});
    try {
      const response=await fetch(endpoint,{method,headers:{"content-type":"application/json"},body:JSON.stringify(transform(new FormData(event.currentTarget)))});
      const value=response.status===204 ? null : await response.json();
      if(!response.ok) throw new Error(value?.detail ?? value?.title ?? "Request failed");
      setState({loading:false,success:"Saved successfully"}); onSuccess?.(value); event.currentTarget.reset();
    } catch(error) { setState({loading:false,error:error instanceof Error?error.message:"Request failed"}); }
  }
  return <form onSubmit={submit}>{children}{state.error&&<div className="alert error" role="alert">{state.error}</div>}{state.success&&<div className="alert" role="status">{state.success}</div>}<button className="button" disabled={state.loading}>{state.loading?"Working…":"Submit"}</button></form>;
}
