import Link from "next/link";
import type { Workspace } from "@/lib/api";

const items = [
  ["Overview", "/dashboard"], ["Sources", "/dashboard/sources"], ["Datasets", "/dashboard/datasets"],
  ["Search", "/dashboard/search"], ["Ask", "/dashboard/ask"], ["Operations", "/dashboard/operations"], ["Settings", "/dashboard/settings"]
] as const;

export function Shell({ children, workspace }: { children: React.ReactNode; workspace?: Workspace }) {
  const q = workspace ? `?workspace=${workspace.id}` : "";
  return <div className="shell">
    <aside className="sidebar">
      <div className="logo"><span className="logoMark">OC</span> OpenCivic AI</div>
      <nav className="nav" aria-label="Main navigation">{items.map(([label, href]) => <Link key={href} href={`${href}${q}`}>{label}</Link>)}</nav>
      <div className="sidebarFooter">{workspace ? <><strong>{workspace.name}</strong><br/>{workspace.role}</> : "Select or create a workspace"}</div>
    </aside>
    <div className="main">
      <header className="topbar"><span>{workspace?.name ?? "Workspace setup"}</span><Link className="button secondary" href="/api/auth/logout">Sign out</Link></header>
      <main className="content" id="main">{children}</main>
    </div>
  </div>;
}
