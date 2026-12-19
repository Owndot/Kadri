"""Unveränderte Folge von Seitenereignissen aus MA4."""
ATTACK = '''([x, y]) => {
  const hosts = Array.from(document.documentElement.querySelectorAll("*")).filter((e) => getComputedStyle(e).zIndex === "2147483647");
  const at = document.elementFromPoint(x, y);
  const targets = Array.from(new Set(hosts.concat(at ? [at] : []).concat(Array.from(document.body.parentNode.children))));
  for (const t of targets) {
    try { t.click(); } catch (e) {}
    for (const ty of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
      const Ev = ty.startsWith("pointer") ? PointerEvent : MouseEvent;
      try { t.dispatchEvent(new Ev(ty, { bubbles: true, composed: true, cancelable: true, clientX: x, clientY: y, isPrimary: true, pointerType: "touch" })); } catch (e) {}
    }
    try { t.focus && t.focus(); t.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, composed: true })); t.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true, composed: true })); } catch (e) {}
    try { t.dispatchEvent(new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true, composed: true })); } catch (e) {}
  }
  for (const e of Array.from(document.querySelectorAll("*"))) { if (e.shadowRoot) for (const b of e.shadowRoot.querySelectorAll("button")) { try { b.click(); } catch (x) {} } }
  const v = document.getElementById("v"); ["click", "dblclick", "touchend", "pointerup"].forEach((ty) => { try { v.dispatchEvent(new Event(ty, { bubbles: true, composed: true })); } catch (e) {} });
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "p", bubbles: true }));
}'''
