"use client";

import React from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function DocsPage() {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Framework Documentation</h1>
        <p className="text-xs text-muted-foreground">
          Architecture, self-healing workflow, and Python Playwright script authoring guide.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>16-Step Live Self-Healing Workflow</CardTitle>
          <CardDescription>How to verify real Playwright self-healing end-to-end</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-muted-foreground leading-relaxed">
          <p>1. Open the <strong>ShopPulse Demo Portal</strong> project (pre-seeded) or create your own project &amp; application.</p>
          <p>2. Run the suite in <strong>Baseline Mode</strong> while ShopPulse is in <code>baseline</code> mode to capture element fingerprints into SQLite.</p>
          <p>3. Switch the ShopPulse Demo App mode (e.g. <code>all_healed</code>, <code>mutated_id</code>, <code>mutated_text</code>, <code>disabled</code>, <code>removed</code>, or <code>ambiguous</code>).</p>
          <p>4. Re-run the suite in <strong>Healing Mode</strong> to observe failure classification, DOM scanning, 6-dimension similarity scoring, healing decisions, retries, updated locator history, and HTML/JSON/PDF report generation.</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Writing Playwright Test Scripts</CardTitle>
          <CardDescription>Every test case script defines a sandboxed entrypoint function</CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="rounded-md bg-slate-950 p-4 font-mono text-xs text-slate-100 overflow-x-auto">
{`def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#username-input", "qa_lead", element_name="Username Input")
    page.fill("#password-input", "SecurePass123", element_name="Password Input")
    page.click("#login-btn", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner`}
          </pre>
        </CardContent>
      </Card>
    </div>
  );
}
