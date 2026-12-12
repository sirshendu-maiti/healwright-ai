from __future__ import annotations

from typing import Any, Dict, List


DOM_SCAN_JS = r"""
() => {
  const INTERACTIVE_SELECTOR = [
    'button',
    'input',
    'a',
    'select',
    'textarea',
    'label',
    '[role]',
    '[onclick]',
    '[data-testid]'
  ].join(',');

  function inferRole(el) {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit.toLowerCase();
    const tag = el.tagName.toLowerCase();
    if (tag === 'button') return 'button';
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'label') return 'label';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'submit' || t === 'button' || t === 'reset') return 'button';
      if (t === 'checkbox') return 'checkbox';
      if (t === 'radio') return 'radio';
      return 'textbox';
    }
    return '';
  }

  function getXPath(el) {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return `//*[@id="${el.id.replace(/"/g, '\\"')}"]`;
    const parts = [];
    let current = el;
    while (current && current.nodeType === 1) {
      let index = 1;
      let sibling = current.previousElementSibling;
      while (sibling) {
        if (sibling.tagName === current.tagName) index++;
        sibling = sibling.previousElementSibling;
      }
      const tag = current.tagName.toLowerCase();
      parts.unshift(`${tag}[${index}]`);
      current = current.parentElement;
    }
    return '/' + parts.join('/');
  }

  function escapeCss(val) {
    if (window.CSS && CSS.escape) return CSS.escape(val);
    return val.replace(/([ #;?%&,.+*~':"!^$[\]()=>|\/@])/g, '\\$1');
  }

  function getCssSelector(el) {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) {
      return `#${escapeCss(el.id)}`;
    }
    const testId = el.getAttribute('data-testid');
    if (testId) {
      return `[data-testid="${testId.replace(/"/g, '\\"')}"]`;
    }
    const nameAttr = el.getAttribute('name');
    const tag = el.tagName.toLowerCase();
    if (nameAttr) {
      const candidate = `${tag}[name="${nameAttr.replace(/"/g, '\\"')}"]`;
      if (document.querySelectorAll(candidate).length === 1) return candidate;
    }
    const parts = [];
    let current = el;
    while (current && current.nodeType === 1 && current !== document.documentElement) {
      const cTag = current.tagName.toLowerCase();
      if (current.id) {
        parts.unshift(`#${escapeCss(current.id)}`);
        break;
      }
      let nth = 1;
      let sib = current.previousElementSibling;
      while (sib) {
        if (sib.tagName === current.tagName) nth++;
        sib = sib.previousElementSibling;
      }
      parts.unshift(`${cTag}:nth-of-type(${nth})`);
      current = current.parentElement;
    }
    return parts.join(' > ');
  }

  function isVisible(el, rect) {
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0) {
      return false;
    }
    if (rect.width <= 0 || rect.height <= 0) return false;
    return true;
  }

  const seen = new Set();
  const elements = Array.from(document.querySelectorAll(INTERACTIVE_SELECTOR));
  const results = [];
  const vw = window.innerWidth || 1280;
  const vh = window.innerHeight || 720;

  for (const el of elements) {
    if (seen.has(el)) continue;
    seen.add(el);

    const rect = el.getBoundingClientRect();
    const visible = isVisible(el, rect);
    const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';

    const attrKeys = [
      'type', 'name', 'placeholder', 'aria-label', 'data-testid',
      'href', 'title', 'value', 'alt', 'for', 'autocomplete'
    ];
    const attributes = {};
    for (const key of attrKeys) {
      const val = el.getAttribute(key);
      if (val !== null && val !== '') {
        attributes[key] = val;
      }
    }

    const rawText = (el.innerText || el.textContent || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') || '').trim();
    const innerText = rawText.replace(/\s+/g, ' ').slice(0, 200);
    const classes = Array.from(el.classList || []);
    const parent = el.parentElement;
    const childTags = Array.from(el.children || []).map(c => c.tagName.toLowerCase()).slice(0, 20);

    results.push({
      tag_name: el.tagName.toLowerCase(),
      element_id: el.id || null,
      css_classes: classes,
      inner_text: innerText,
      xpath: getXPath(el),
      css_selector: getCssSelector(el),
      aria_role: inferRole(el) || null,
      attributes: attributes,
      bbox_x: Math.round(rect.x * 100) / 100,
      bbox_y: Math.round(rect.y * 100) / 100,
      bbox_width: Math.round(rect.width * 100) / 100,
      bbox_height: Math.round(rect.height * 100) / 100,
      viewport_width: vw,
      viewport_height: vh,
      parent_tag: parent ? parent.tagName.toLowerCase() : null,
      parent_id: parent && parent.id ? parent.id : null,
      children_count: el.children ? el.children.length : 0,
      children_tags: childTags,
      is_visible: visible,
      is_enabled: !disabled,
      page_url: window.location.href
    });
  }

  return results;
}
"""


SINGLE_ELEMENT_JS = r"""
(el) => {
  function inferRole(el) {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit.toLowerCase();
    const tag = el.tagName.toLowerCase();
    if (tag === 'button') return 'button';
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'label') return 'label';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'submit' || t === 'button' || t === 'reset') return 'button';
      if (t === 'checkbox') return 'checkbox';
      if (t === 'radio') return 'radio';
      return 'textbox';
    }
    return '';
  }

  function getXPath(el) {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return `//*[@id="${el.id.replace(/"/g, '\\"')}"]`;
    const parts = [];
    let current = el;
    while (current && current.nodeType === 1) {
      let index = 1;
      let sibling = current.previousElementSibling;
      while (sibling) {
        if (sibling.tagName === current.tagName) index++;
        sibling = sibling.previousElementSibling;
      }
      const tag = current.tagName.toLowerCase();
      parts.unshift(`${tag}[${index}]`);
      current = current.parentElement;
    }
    return '/' + parts.join('/');
  }

  function escapeCss(val) {
    if (window.CSS && CSS.escape) return CSS.escape(val);
    return val.replace(/([ #;?%&,.+*~':"!^$[\]()=>|\/@])/g, '\\$1');
  }

  function getCssSelector(el) {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return `#${escapeCss(el.id)}`;
    const testId = el.getAttribute('data-testid');
    if (testId) return `[data-testid="${testId.replace(/"/g, '\\"')}"]`;
    const nameAttr = el.getAttribute('name');
    const tag = el.tagName.toLowerCase();
    if (nameAttr) {
      const candidate = `${tag}[name="${nameAttr.replace(/"/g, '\\"')}"]`;
      if (document.querySelectorAll(candidate).length === 1) return candidate;
    }
    const parts = [];
    let current = el;
    while (current && current.nodeType === 1 && current !== document.documentElement) {
      const cTag = current.tagName.toLowerCase();
      if (current.id) {
        parts.unshift(`#${escapeCss(current.id)}`);
        break;
      }
      let nth = 1;
      let sib = current.previousElementSibling;
      while (sib) {
        if (sib.tagName === current.tagName) nth++;
        sib = sib.previousElementSibling;
      }
      parts.unshift(`${cTag}:nth-of-type(${nth})`);
      current = current.parentElement;
    }
    return parts.join(' > ');
  }

  const rect = el.getBoundingClientRect();
  const style = window.getComputedStyle(el);
  const visible = !(style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0 || rect.width <= 0 || rect.height <= 0);
  const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';

  const attrKeys = [
    'type', 'name', 'placeholder', 'aria-label', 'data-testid',
    'href', 'title', 'value', 'alt', 'for', 'autocomplete'
  ];
  const attributes = {};
  for (const key of attrKeys) {
    const val = el.getAttribute(key);
    if (val !== null && val !== '') {
      attributes[key] = val;
    }
  }

  const rawText = (el.innerText || el.textContent || el.value || el.getAttribute('aria-label') || el.getAttribute('placeholder') || '').trim();
  const innerText = rawText.replace(/\s+/g, ' ').slice(0, 200);
  const classes = Array.from(el.classList || []);
  const parent = el.parentElement;
  const childTags = Array.from(el.children || []).map(c => c.tagName.toLowerCase()).slice(0, 20);

  return {
    tag_name: el.tagName.toLowerCase(),
    element_id: el.id || null,
    css_classes: classes,
    inner_text: innerText,
    xpath: getXPath(el),
    css_selector: getCssSelector(el),
    aria_role: inferRole(el) || null,
    attributes: attributes,
    bbox_x: Math.round(rect.x * 100) / 100,
    bbox_y: Math.round(rect.y * 100) / 100,
    bbox_width: Math.round(rect.width * 100) / 100,
    bbox_height: Math.round(rect.height * 100) / 100,
    viewport_width: window.innerWidth || 1280,
    viewport_height: window.innerHeight || 720,
    parent_tag: parent ? parent.tagName.toLowerCase() : null,
    parent_id: parent && parent.id ? parent.id : null,
    children_count: el.children ? el.children.length : 0,
    children_tags: childTags,
    is_visible: visible,
    is_enabled: !disabled,
    page_url: window.location.href
  };
}
"""


class DOMScanner:
    """Scans interactive DOM elements inside a Playwright page using page.evaluate()."""

    @staticmethod
    def scan(page: Any) -> List[Dict[str, Any]]:
        candidates = page.evaluate(DOM_SCAN_JS)
        return candidates or []

    @staticmethod
    def inspect_locator(locator: Any) -> Dict[str, Any] | None:
        try:
            if locator.count() == 0:
                return None
            return locator.first.evaluate(SINGLE_ELEMENT_JS)
        except Exception:
            return None
