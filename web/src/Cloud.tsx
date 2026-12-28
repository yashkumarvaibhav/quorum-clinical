import { useEffect, useRef } from 'react'
import { population as illustrationSize, type Answer } from './demo'
import { snapshot } from './sample'

const population = snapshot?.population ?? illustrationSize

// A rippled torus made of individual helices, with a loose halo of outliers.
// Positions are in model space. Rotation and perspective are applied after gathering.
function particles() {
  let seed = 63
  const random = () =>
    (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296
  return Array.from({ length: population }, (_, i) => {
    const u = ((i % 160) * Math.PI) / 80,
      v = (Math.floor(i / 160) * Math.PI) / 20 + u * 2
    const scatter = random() ** 8
    const r =
      0.22 +
      0.07 * Math.sin(u * 3 + 0.6) +
      0.04 * Math.sin(v * 3 + u) +
      scatter * random() * 0.53
    const radius = 0.72 + r * Math.cos(v) + 0.05 * Math.sin(3 * u)
    const a = u + 0.13 * Math.sin(v) + random() * 0.011
    const x = radius * Math.cos(a),
      y = radius * Math.sin(a)
    const z = r * Math.sin(v) + 0.18 * Math.cos(2 * u + 0.9)
    const az = random() * 6.283,
      h = random() * 2 - 1,
      g = 0.229 * Math.cbrt(random()),
      s = g * Math.sqrt(1 - h * h)
    return {
      x,
      y,
      z,
      gx: s * Math.cos(az),
      gy: s * Math.sin(az),
      gz: g * h,
      size: 0.45 + random() ** 3 * 1.45,
      rank: snapshot ? i : (i * 3571) % population,
      scatter,
    }
  })
}
// Reuse the same geometry across rotations, questions and sign-in.
let geometry: ReturnType<typeof particles> | undefined

export function Cloud({
  answer,
  cycle = 0,
  interactive = false,
}: {
  answer: Answer
  cycle?: number
  interactive?: boolean
}) {
  const background = useRef<HTMLCanvasElement>(null)
  const ref = useRef<HTMLCanvasElement>(null)
  const turn = useRef({ x: 0, y: 0 })
  const redraw = useRef(() => {})
  const drag = useRef<{ x: number; y: number } | null>(null)
  const count = answer.kind === 'released' ? answer.count : 0
  useEffect(() => {
    const el = ref.current!,
      ctx = el.getContext('2d', { willReadFrequently: true })
    if (!ctx) return
    const dots = (geometry ??= particles())
    const still = dots.filter((p) => p.rank >= (count || 120))
    const moving = dots.filter((p) => p.rank < (count || 120))
    const base = background.current!
    const layer = base.getContext('2d', { willReadFrequently: true })!
    let dirty = true
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    let start = performance.now(),
      frame = 0,
      progress = 1
    function render(
      target: CanvasRenderingContext2D,
      group: typeof dots,
      active: boolean,
    ) {
      const width = el.width

      const pitch = 0.53 + turn.current.y,
        yaw = -0.32 + turn.current.x
      const c = Math.cos(pitch),
        s = Math.sin(pitch),
        a = Math.cos(yaw),
        b = Math.sin(yaw)
      const gather = count ? progress : Math.sin(progress * Math.PI) * 0.8
      const scale = width / 600
      target.setTransform(scale, 0, 0, scale, width / 2, width / 2)

      for (const p of group) {
        // A refusal moves a fixed illustrative wave. It never receives a hidden count.

        const t = active ? gather : 0
        const x = p.x + (p.gx - p.x) * t,
          y = p.y + (p.gy - p.y) * t,
          z = p.z + (p.gz - p.z) * t
        const rx = x * a - z * b,
          rz = x * b + z * a,
          ry = y * c - rz * s,
          depth = y * s + rz * c
        const k = 1 / (1 - depth * 0.27)
        const gold = active && count && t > 0.64
        const size =
          (gold ? 2.25 + p.size * 1.2 : p.size * (1.48 + depth * 0.68)) * k
        target.globalAlpha = gold
          ? 0.95
          : Math.max(0.14, 0.76 + depth * 0.47 - p.scatter * 0.41)
        target.fillStyle = gold
          ? depth > 0.03
            ? '#ffc45a'
            : '#ff9f00'
          : depth > 0.1
            ? '#003cff'
            : depth > -0.36
              ? '#245cff'
              : '#739aff'
        target.beginPath()
        target.arc(
          (rx * 0.86 + ry * 0.51) * k * 210,
          (ry * 0.86 - rx * 0.51) * k * 210,
          size,
          0,
          Math.PI * 2,
        )
        target.fill()
      }
      target.resetTransform()
      target.globalAlpha = 1
    }
    // Split the initial background paint across frames. Rotation and
    // reduced motion always paint the entire field immediately.
    let chunk = 0
    function paint(initial = false) {
      if (!ctx || !el.width) return
      if (dirty) {
        layer.clearRect(0, 0, base.width, base.height)
        cancelAnimationFrame(chunk)
        if (initial && !motion.matches) {
          const batch = 650
          function next(start: number) {
            render(layer, still.slice(start, start + batch), false)
            if (start + batch < still.length)
              chunk = requestAnimationFrame(() => next(start + batch))
          }
          next(0)
        } else render(layer, still, false)
        dirty = false
      }
      ctx.clearRect(0, 0, el.width, el.height)
      render(ctx, moving, true)
    }
    function draw(now: number) {
      const t = motion.matches ? 1 : Math.min(1, (now - start) / 1120)
      progress = t * t * (3 - 2 * t)
      paint()
      if (t < 1) frame = requestAnimationFrame(draw)
    }
    const resize = () => {
      const w = Math.floor(el.clientWidth * Math.min(devicePixelRatio, 2))
      if (!dirty && el.width === w && base.width === w && el.height === w)
        return
      const initial = el.width === 300
      el.width = el.height = base.width = base.height = w
      dirty = true
      progress = interactive && !motion.matches && frame === 0 ? 0 : progress
      paint(initial)
    }
    const observer = new ResizeObserver(resize)
    observer.observe(el)
    redraw.current = () => {
      dirty = true
      paint()
    }
    resize()
    if (interactive && !motion.matches) {
      start = performance.now()
      frame = requestAnimationFrame(draw)
    }
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
      cancelAnimationFrame(chunk)
    }
  }, [count, cycle, interactive])
  function rotate(x: number, y: number) {
    turn.current.x += x
    turn.current.y += y
    redraw.current()
  }
  return (
    <>
      <canvas aria-hidden="true" ref={background} />
      <canvas
        ref={ref}
        aria-hidden={!interactive}
        tabIndex={interactive ? 0 : undefined}
        role={interactive ? 'img' : undefined}
        aria-label={
          interactive
            ? '3D sample population. Drag or use arrow keys to rotate.'
            : undefined
        }
        onKeyDown={(e) => {
          const d = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].indexOf(
            e.key,
          )
          if (d < 0) return
          e.preventDefault()
          rotate(
            d < 2 ? (d ? 0.15 : -0.15) : 0,
            d >= 2 ? (d === 2 ? -0.15 : 0.15) : 0,
          )
        }}
        onPointerDown={(e) => {
          if (!interactive) return
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = { x: e.clientX, y: e.clientY }
        }}
        onLostPointerCapture={() => (drag.current = null)}
        onPointerMove={(e) => {
          if (!drag.current) return
          rotate(
            (e.clientX - drag.current.x) * 0.009,
            (e.clientY - drag.current.y) * 0.009,
          )
          drag.current = { x: e.clientX, y: e.clientY }
        }}
      />
    </>
  )
}
