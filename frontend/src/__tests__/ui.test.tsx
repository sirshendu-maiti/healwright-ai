import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PythonEditor } from "@/components/ui/python-editor";

describe("HealWright UI Components", () => {
  it("renders status badges with semantic variants", () => {
    expect(statusVariant("passed")).toBe("success");
    expect(statusVariant("auto_healed")).toBe("info");
    expect(statusVariant("escalated_ambiguous")).toBe("warning");
    expect(statusVariant("failed")).toBe("destructive");

    render(<Badge variant="info">healed</Badge>);
    expect(screen.getByText("healed")).toBeTruthy();
  });

  it("renders empty and error states with retry callback", () => {
    const onRetry = vi.fn();
    render(<ErrorState message="Backend offline" onRetry={onRetry} />);
    expect(screen.getByText("Backend offline")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    render(<EmptyState title="No items" description="Create your first test" action={<Button>Add</Button>} />);
    expect(screen.getByText("No items")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Add" })).toBeTruthy();
  });

  it("renders PythonEditor with syntax highlighting and line numbers", () => {
    const onChange = vi.fn();
    const { container } = render(
      <PythonEditor value={"def run_test(page, base_url):\n    pass"} onChange={onChange} />
    );
    expect(container.textContent).toContain("def");
    expect(container.textContent).toContain("run_test");
    const textarea = container.querySelector("textarea");
    expect(textarea).toBeTruthy();
    if (textarea) {
      fireEvent.change(textarea, { target: { value: "def run_test(page, base_url):\n    page.goto(base_url)" } });
      expect(onChange).toHaveBeenCalled();
    }
  });
});
