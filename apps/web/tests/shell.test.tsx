import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Shell } from "@/components/Shell";

describe("Shell", () => {
  it("renders accessible navigation and workspace", () => {
    render(<Shell workspace={{ id: "w1", name: "Civic Lab", slug: "civic-lab", status: "active", role: "owner" }}><h1>Dashboard</h1></Shell>);
    expect(screen.getByRole("navigation", { name: "Main navigation" })).toBeInTheDocument();
    expect(screen.getAllByText("Civic Lab")).toHaveLength(2);
    expect(screen.getByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
  });
});
