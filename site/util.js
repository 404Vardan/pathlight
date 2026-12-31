// Small helpers for both pages.
export const $ = id => document.getElementById(id);
export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const mix = (a, b, t) => a + (b - a) * t;
// 0 before `from`, 1 after `to`, smooth in between.
export const ramp = (p, from, to) => { const t = clamp((p - from) / (to - from)); return t * t * (3 - 2 * t); };

export function make(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function list(words) {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

export const number = n => n.toLocaleString("en");

/** Add the class "lit" the first time an element is seen. */
export function lightUp(element) {
  const watch = new IntersectionObserver(([entry]) => {
    if (entry.isIntersecting) { element.classList.add("lit"); watch.disconnect(); }
  }, { threshold: 0.35 });
  watch.observe(element);
}

/** Load the 3D house. Without WebGL the words still work. */
export async function with3D(use) {
  try {
    await Promise.all(["700 100px Overpass", "800 100px Overpass"].map(f => document.fonts.load(f)));
    const { World } = await import("./world.js");
    return use(World);
  } catch (error) {
    console.warn("3D is off:", error.message);
    document.body.classList.add("flat");
  }
}
