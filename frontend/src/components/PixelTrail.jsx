import { useEffect, useRef } from 'react';

import './PixelTrail.css';

export default function PixelTrail({

  gridSize = 50,

  trailSize = 0.1,

  maxAge = 500,

  interpolate = 5,

  color = '#A855F7',

  shape = 'square',

  gap = 0.08,

  decay = 'fade',

  shine = 0.6,

  glow = 0.4,

  trailColor,

  gooeyFilter = { strength: 2 },

  className = '',

  style

}) {

  const canvasRef = useRef(null);

  const filterId = `pixel-goo-${useRef(Math.random().toString(36).slice(2, 8)).current}`;

  const activeColor = trailColor || color;

  useEffect(() => {

    const canvas = canvasRef.current;

    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx || !canvas.parentElement) return;

    let raf = 0;

    let lastX = null;

    let lastY = null;

    const cells = new Map();

    const resize = () => {

      const rect = canvas.parentElement.getBoundingClientRect();

      const dpr = Math.min(window.devicePixelRatio || 1, 2);

      canvas.width = Math.max(1, Math.floor(rect.width * dpr));

      canvas.height = Math.max(1, Math.floor(rect.height * dpr));

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    };

    const stamp = (clientX, clientY) => {

      const rect = canvas.getBoundingClientRect();

      const x = clientX - rect.left;

      const y = clientY - rect.top;

      const cellSize = rect.width / gridSize;
      if (cellSize <= 0) return;

      const radius = Math.max(1, Math.round((rect.width * trailSize) / (cellSize * 2)));

      const now = performance.now();

      const steps = lastX === null ? 1 : Math.max(1, interpolate);

      for (let s = 0; s < steps; s++) {

        const px = lastX === null ? x : lastX + ((x - lastX) * s) / steps;

        const py = lastY === null ? y : lastY + ((y - lastY) * s) / steps;

        const cx = Math.floor(px / cellSize);

        const cy = Math.floor(py / cellSize);

        for (let dx = -radius; dx <= radius; dx++) {

          for (let dy = -radius; dy <= radius; dy++) {

            if (dx * dx + dy * dy <= radius * radius) {

              cells.set(`${cx + dx},${cy + dy}`, { col: cx + dx, row: cy + dy, born: now });

            }

          }

        }

      }

      lastX = x;

      lastY = y;

    };

    const onMove = e => stamp(e.clientX, e.clientY);

    const onLeave = () => {

      lastX = null;

      lastY = null;

    };

    const rect = canvas.parentElement.getBoundingClientRect();

    let sweepT = 0;

    const autoSweep = setInterval(() => {

      sweepT += 0.08;

      if (sweepT > Math.PI * 2) {

        clearInterval(autoSweep);

        lastX = null;

        lastY = null;

        return;

      }

      const x = rect.left + rect.width * (0.2 + 0.6 * (sweepT / (Math.PI * 2)));

      const y = rect.top + rect.height * (0.5 + 0.14 * Math.sin(sweepT * 2));

      stamp(x, y);

    }, 16);

    const draw = now => {

      const w = canvas.clientWidth;

      const h = canvas.clientHeight;

      const cellSize = w / gridSize;

      const pad = cellSize * gap;

      const size = Math.max(1, cellSize - pad * 2);

      ctx.clearRect(0, 0, w, h);

      if (glow > 0) {

        ctx.shadowColor = activeColor;

        ctx.shadowBlur = cellSize * glow * 2.2;

      } else {

        ctx.shadowBlur = 0;

      }

      for (const [key, cell] of cells.entries()) {

        const age = now - cell.born;

        if (age >= maxAge) {

          cells.delete(key);

          continue;

        }

        const life = 1 - age / maxAge;

        const alpha = decay === 'fade' ? life : 1;

        const s = decay === 'shrink' ? size * life : size;

        const x = cell.col * cellSize + pad + (size - s) / 2;

        const y = cell.row * cellSize + pad + (size - s) / 2;

        ctx.globalAlpha = Math.max(0, Math.min(1, alpha));

        ctx.fillStyle = activeColor;

        if (shape === 'circle') {

          ctx.beginPath();

          ctx.arc(x + s / 2, y + s / 2, s / 2, 0, Math.PI * 2);

          ctx.fill();

        } else {

          ctx.fillRect(x, y, s, s);

        }

        if (shine > 0 && life > 0.5) {

          ctx.globalAlpha = (life - 0.5) * shine;

          ctx.fillStyle = '#ffffff';

          ctx.fillRect(x, y, s, Math.max(1, s * 0.25));

        }

      }

      ctx.globalAlpha = 1;

      raf = requestAnimationFrame(draw);

    };

    resize();

    window.addEventListener('resize', resize);

    window.addEventListener('pointermove', onMove, { passive: true });

    window.addEventListener('pointerleave', onLeave);

    raf = requestAnimationFrame(draw);

    return () => {

      clearInterval(autoSweep);

      cancelAnimationFrame(raf);

      window.removeEventListener('resize', resize);

      window.removeEventListener('pointermove', onMove);

      window.removeEventListener('pointerleave', onLeave);

    };

  }, [gridSize, trailSize, maxAge, interpolate, activeColor, shape, gap, decay, shine, glow]);

  const useGoo = gooeyFilter && gooeyFilter.strength > 0;

  return (
    <div
      aria-hidden="true"
      className={`pixel-trail-wrapper ${className}`}
      style={style}
    >
      {useGoo && (
        <svg
          aria-hidden="true"
          height="0"
          style={{ position: "absolute" }}
          width="0"
        >
          <defs>
            <filter id={filterId}>
              <feGaussianBlur
                in="SourceGraphic"
                result="blur"
                stdDeviation={gooeyFilter.strength}
              />
              <feColorMatrix
                in="blur"
                mode="matrix"
                result="goo"
                values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7"
              />
            </filter>
          </defs>
        </svg>
      )}
      <canvas
        ref={canvasRef}
        className="pixel-canvas"
        style={{ filter: useGoo ? `url(#${filterId})` : undefined }}
      />
    </div>
  );
}
