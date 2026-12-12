from __future__ import annotations

import os
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="ShopPulse Demo Target App", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

VALID_MODES = {
    "baseline",
    "mutated_id",
    "mutated_classes",
    "mutated_xpath",
    "mutated_text",
    "mutated_position",
    "mutated_parent",
    "all_healed",
    "removed",
    "disabled",
    "ambiguous",
}

_CURRENT_MODE = os.getenv("DEMO_INITIAL_MODE", "baseline")


class ModePayload(BaseModel):
    mode: str


@app.get("/health")
def health():
    return {"status": "ok", "mode": _CURRENT_MODE}


@app.get("/api/mode")
def get_mode():
    return {"mode": _CURRENT_MODE, "available_modes": sorted(VALID_MODES)}


@app.post("/api/mode")
def set_mode(payload: ModePayload):
    global _CURRENT_MODE
    if payload.mode not in VALID_MODES:
        return {"error": f"Invalid mode. Choose from {sorted(VALID_MODES)}"}
    _CURRENT_MODE = payload.mode
    return {"mode": _CURRENT_MODE}


@app.get("/", response_class=HTMLResponse)
def render_app(mode: str | None = Query(default=None)):
    active_mode = mode if (mode in VALID_MODES) else _CURRENT_MODE

    # Determine DOM mutations based on active_mode
    use_mutated_id = active_mode in {"mutated_id", "all_healed"}
    use_mutated_cls = active_mode in {"mutated_classes", "all_healed"}
    use_mutated_xpath = active_mode in {"mutated_xpath", "all_healed"}
    use_mutated_text = active_mode in {"mutated_text", "all_healed"}
    use_mutated_pos = active_mode in {"mutated_position"}
    use_mutated_parent = active_mode in {"mutated_parent", "all_healed"}

    user_id = "user-account-input" if use_mutated_id else "username-input"
    pass_id = "user-secret-input" if use_mutated_id else "password-input"
    login_id = "signin-submit-btn" if use_mutated_id else "login-btn"
    login_cls = "cta-v2-button primary-glow" if use_mutated_cls else "btn-primary"
    login_text = "Log In Now" if use_mutated_text else "Sign In"

    save_id = "persist-prefs-btn" if use_mutated_id else "save-settings-btn"
    save_cls = "cta-v2-button success-pill" if use_mutated_cls else "btn-save"
    save_text = "Update Preferences" if use_mutated_text else "Save Settings"

    parent_tag = "section" if use_mutated_parent else "form"
    parent_id = "auth-card-shell-v2" if use_mutated_parent else "login-form"

    order_disabled = "disabled" if active_mode == "disabled" else ""
    show_delete_btn = active_mode != "removed"
    is_ambiguous = active_mode == "ambiguous"

    extra_wrap_start = '<div class="xpath-shift-outer"><div class="xpath-shift-inner">' if use_mutated_xpath else ""
    extra_wrap_end = "</div></div>" if use_mutated_xpath else ""

    btn_flex_order = "display:flex; justify-content:flex-end; margin-top:-12px;" if use_mutated_pos else ""

    if is_ambiguous:
        settings_buttons_html = """
          <div class="action-row" id="settings-actions">
            <button type="button" id="save-option-alpha" class="btn-save" onclick="onSave('Alpha')">Save Settings</button>
            <button type="button" id="save-option-beta" class="btn-save" onclick="onSave('Beta')">Save Settings</button>
          </div>
        """
    else:
        settings_buttons_html = f"""
          <div class="action-row" id="settings-actions" style="{btn_flex_order}">
            <button type="button" id="{save_id}" class="{save_cls}" role="button" onclick="onSave('Saved')">{save_text}</button>
          </div>
        """

    delete_html = (
        '<button type="button" id="delete-account-btn" class="btn-danger" onclick="onDelete()">Delete Account</button>'
        if show_delete_btn
        else '<span class="muted" id="delete-removed-notice">Account deletion temporarily unavailable.</span>'
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ShopPulse Portal ({active_mode})</title>
  <style>
    body {{ font-family: Inter, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }}
    .shell {{ max-width: 920px; margin: 0 auto; }}
    .topbar {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 20px; background: #1e293b; border: 1px solid #334155; border-radius: 10px; margin-bottom: 20px; }}
    .brand {{ font-weight: 700; font-size: 18px; color: #38bdf8; }}
    .mode-bar {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
    select, input {{ background: #0f172a; color: #f8fafc; border: 1px solid #334155; border-radius: 6px; padding: 9px 12px; font-size: 14px; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 22px; margin-bottom: 18px; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
    .field {{ margin-bottom: 14px; display: flex; flex-direction: column; gap: 6px; }}
    button {{ cursor: pointer; border: none; border-radius: 6px; padding: 10px 16px; font-weight: 600; font-size: 14px; }}
    button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    .btn-primary, .cta-v2-button.primary-glow {{ background: #2563eb; color: #ffffff; }}
    .btn-save, .cta-v2-button.success-pill {{ background: #059669; color: #ffffff; }}
    .btn-danger {{ background: #dc2626; color: #ffffff; }}
    .btn-order {{ background: #7c3aed; color: #ffffff; }}
    .banner {{ padding: 12px 16px; border-radius: 8px; background: #064e3b; border: 1px solid #10b981; color: #ecfdf5; margin-bottom: 16px; display: none; }}
    .muted {{ color: #94a3b8; font-size: 13px; }}
    .action-row {{ display: flex; gap: 10px; align-items: center; margin-top: 12px; }}
  </style>
</head>
<body>
  <div class="shell">
    <div class="topbar">
      <div class="brand">ShopPulse Demo Target App</div>
      <div class="mode-bar">
        <span class="muted">Active DOM Mode:</span>
        <select id="mode-switcher" onchange="switchMode(this.value)">
          {''.join(f'<option value="{m}" {"selected" if m == active_mode else ""}>{m}</option>' for m in sorted(VALID_MODES))}
        </select>
      </div>
    </div>

    <div id="status-banner" class="banner"></div>

    <div class="grid">
      <div class="card">
        <h2>Sign In</h2>
        <p class="muted">Target authentication form for Playwright self-healing verification.</p>
        <{parent_tag} id="{parent_id}" onsubmit="event.preventDefault();">
          {extra_wrap_start}
          <div class="field">
            <label for="{user_id}">Username</label>
            <input id="{user_id}" name="username" type="text" placeholder="Enter username" aria-label="Username" />
          </div>
          <div class="field">
            <label for="{pass_id}">Password</label>
            <input id="{pass_id}" name="password" type="password" placeholder="Enter password" aria-label="Password" />
          </div>
          <div style="{btn_flex_order}">
            <button type="submit" id="{login_id}" class="{login_cls}" role="button" onclick="event.preventDefault(); onLogin();">{login_text}</button>
          </div>
          {extra_wrap_end}
        </{parent_tag}>
      </div>

      <div class="card">
        <h2>Workspace Actions</h2>
        <p class="muted">Interactive controls for settings, orders, and account lifecycle scenarios.</p>
        <div id="workspace-panel">
          <div class="field">
            <label for="org-name-input">Workspace Display Name</label>
            <input id="org-name-input" name="org_name" type="text" value="Acme QA Lab" />
          </div>
          {settings_buttons_html}
          <hr style="border-color:#334155; margin: 18px 0;" />
          <div class="action-row">
            <button type="button" id="submit-order-btn" class="btn-order" {order_disabled} onclick="onOrder()">Submit Order</button>
            {delete_html}
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    function showBanner(msg) {{
      const el = document.getElementById('status-banner');
      el.textContent = msg;
      el.style.display = 'block';
    }}
    function onLogin() {{
      const user = document.getElementById('{user_id}').value || 'guest';
      showBanner('Welcome, ' + user + ' — Authenticated successfully');
    }}
    function onSave(label) {{
      showBanner('Preferences updated (' + label + ')');
    }}
    function onOrder() {{
      showBanner('Order #ORD-4092 submitted successfully');
    }}
    function onDelete() {{
      showBanner('Account deletion confirmation opened');
    }}
    async function switchMode(newMode) {{
      await fetch('/api/mode', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ mode: newMode }})
      }});
      window.location.href = '/?mode=' + encodeURIComponent(newMode);
    }}
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html)
