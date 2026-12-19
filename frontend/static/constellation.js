(() => {
  const canvas = document.querySelector(".constellation");
  const context = canvas.getContext("2d");
  if (!context) return;

  const settings = {
    count: 70, depth: 0.5, direction: 20, distance: 0.9, drift: 1,
    fill: 0.5, intensity: 0.25, lineWidth: 1, signals: 0.25, size: 3.5, speed: 1,
  };
  const palette = ["#f70202", "#15a89a", "#4285f4", "#9c60df", "#df971d"];
  const multicolour = canvas.hasAttribute("data-multicolour");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const angle = settings.direction * Math.PI / 180;
  const particles = Array.from({ length: settings.count }, (_, index) => ({
    x: Math.random(), y: Math.random(), phase: Math.random() * Math.PI * 2,
    depth: 1 - settings.depth + Math.random() * settings.depth,
    signal: Math.random() < settings.signals,
    colour: palette[index % palette.length],
  }));

  let width = 0;
  let height = 0;
  let accent = palette[0];
  let ink = "#888";
  let visible = false;
  let frame = 0;
  let lastTime = 0;
  let elapsed = 0;
  let pointer = null;

  function paint() {
    if (!width || !height) return;
    const range = Math.max(66, Math.min(width, height) * 0.22) * settings.distance;
    context.clearRect(0, 0, width, height);
    context.lineWidth = settings.lineWidth;
    for (const node of particles) {
      const phase = elapsed * 0.0007 * settings.speed + node.phase;
      const drift = elapsed * 0.012 * settings.drift * node.depth;
      node.px = ((node.x * width + Math.cos(angle) * drift + Math.cos(phase) * 14) % width + width) % width;
      node.py = ((node.y * height + Math.sin(angle) * drift + Math.sin(phase) * 11) % height + height) % height;
      if (pointer) {
        const dx = node.px - pointer.x;
        const dy = node.py - pointer.y;
        const distance = Math.hypot(dx, dy);
        if (distance > 0 && distance < range) {
          const strength = (1 - distance / range) * 22 / distance;
          node.px += dx * strength;
          node.py += dy * strength;
        }
      }
    }

    for (const [index, node] of particles.entries()) {
      for (let otherIndex = index + 1; otherIndex < particles.length; otherIndex++) {
        const other = particles[otherIndex];
        const gap = Math.hypot(node.px - other.px, node.py - other.py);
        if (gap >= range) continue;
        const signal = node.signal && other.signal;
        context.strokeStyle = signal ? (multicolour ? node.colour : accent) : ink;
        context.globalAlpha = settings.intensity * (1 - gap / range) * (signal ? 1 : 0.5);
        context.beginPath();
        context.moveTo(node.px, node.py);
        context.lineTo(other.px, other.py);
        context.stroke();
      }
      context.fillStyle = node.signal ? (multicolour ? node.colour : accent) : ink;
      context.globalAlpha = settings.intensity * (node.signal ? 1 : settings.fill) * node.depth;
      context.beginPath();
      context.arc(node.px, node.py, settings.size * node.depth / 2, 0, Math.PI * 2);
      context.fill();
    }
  }

  function update(time) {
    const delta = time - lastTime;
    if (delta >= 32) {
      elapsed += lastTime ? Math.min(delta, 50) : 0;
      lastTime = time;
      paint();
    }
    frame = requestAnimationFrame(update);
  }

  function sync() {
    const styles = getComputedStyle(canvas);
    accent = styles.getPropertyValue("--accent").trim() || palette[0];
    ink = styles.getPropertyValue("--ink").trim() || "#888";
    cancelAnimationFrame(frame);
    lastTime = 0;
    pointer = null;
    paint();
    if (visible && !document.hidden && !reducedMotion.matches) frame = requestAnimationFrame(update);
  }

  new ResizeObserver(([entry]) => {
    ({ width, height } = entry.contentRect);
    const scale = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.setTransform(scale, 0, 0, scale, 0, 0);
    paint();
  }).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(canvas);
  new MutationObserver(sync).observe(document.documentElement, {
    attributes: true, attributeFilter: ["data-accent", "data-theme"],
  });
  window.addEventListener("pointermove", (event) => {
    if (!visible || reducedMotion.matches || event.pointerType === "touch") return;
    const bounds = canvas.getBoundingClientRect();
    const x = event.clientX - bounds.left;
    const y = event.clientY - bounds.top;
    pointer = x >= 0 && x <= width && y >= 0 && y <= height ? { x, y } : null;
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { pointer = null; });
  document.addEventListener("visibilitychange", sync);
  reducedMotion.addEventListener("change", sync);
})();
