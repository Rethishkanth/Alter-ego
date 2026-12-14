import { useEffect, useRef, useState } from 'react';
import { useReducedMotion } from 'framer-motion';
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';
import { FOCUS } from './focus';

const AUTO_MS = 6000;
const DRAG_PX = 40;

const mod = (n, m) => ((n % m) + m) % m;

/** Signed distance of card `i` from the front position, in -n/2..n/2. */
function offsetOf(i, pos, n) {
    let o = mod(i - pos, n);
    if (o > n / 2) o -= n;
    return o;
}

function geometry(width) {
    const wide = width >= 720;
    const cardW = wide ? 264 : Math.min(264, Math.round(width * 0.68));
    const cardH = Math.round(cardW * 1.32);
    const gap = wide
        ? Math.min(cardW * 0.92, Math.max(cardW * 0.4, (width / 2 - cardW * 0.2) / 2))
        : cardW * 0.58;
    return { cardW, cardH, gap };
}

/**
 * A curved 3D row of cards: CSS perspective plus rotateY. Operable with the arrow keys on the control bar,
 * the previous and next buttons, or a horizontal drag. It rotates slowly by itself, pauses on hover and
 * focus (and with the pause button), and is completely static under prefers-reduced-motion.
 * Every card stays in the reading order for assistive tech; nothing inside a card takes focus.
 */
export default function Carousel3D({ cards, label = 'Carousel', initialIndex = 0 }) {
    const n = cards.length;
    const reduce = useReducedMotion();
    const [pos, setPos] = useState(initialIndex);
    const [paused, setPaused] = useState(false);
    const [hover, setHover] = useState(false);
    const [focused, setFocused] = useState(false);
    const [width, setWidth] = useState(1100);
    const [, setTick] = useState(0);
    const rootRef = useRef(null);
    const prevOffsets = useRef(null);
    const dragStart = useRef(null);

    const index = mod(pos, n);
    const auto = !reduce && !paused && !hover && !focused;

    useEffect(() => {
        const el = rootRef.current;
        if (!el) return undefined;
        setWidth(el.clientWidth || 1100);
        if (typeof ResizeObserver === 'undefined') return undefined;
        const ro = new ResizeObserver(() => setWidth(el.clientWidth || 1100));
        ro.observe(el);
        return () => ro.disconnect();
    }, []);

    useEffect(() => {
        if (!auto) return undefined;
        const id = setInterval(() => setPos((p) => p + 1), AUTO_MS);
        return () => clearInterval(id);
    }, [auto]);

    const offsets = cards.map((_, i) => offsetOf(i, pos, n));
    const previous = prevOffsets.current;
    const jumped = offsets.map((o, i) => previous !== null && Math.abs(o - previous[i]) > n / 2);

    useEffect(() => {
        prevOffsets.current = offsets;
        if (!jumped.some(Boolean)) return undefined;
        // A card that wrapped from one edge to the other re-appears with a fade instead of sweeping across.
        const id = requestAnimationFrame(() => setTick((t) => t + 1));
        return () => cancelAnimationFrame(id);
    });

    function step(delta) {
        setPos((p) => p + delta);
    }

    function onKeyDown(event) {
        if (event.key === 'ArrowRight') { event.preventDefault(); step(1); }
        else if (event.key === 'ArrowLeft') { event.preventDefault(); step(-1); }
        else if (event.key === 'Home') { event.preventDefault(); setPos((p) => p - mod(p, n)); }
        else if (event.key === 'End') { event.preventDefault(); setPos((p) => p - mod(p, n) + n - 1); }
    }

    function onPointerDown(event) {
        dragStart.current = { x: event.clientX, y: event.clientY };
    }

    function onPointerUp(event) {
        const start = dragStart.current;
        dragStart.current = null;
        if (!start) return;
        const dx = event.clientX - start.x;
        if (Math.abs(dx) >= DRAG_PX && Math.abs(dx) > Math.abs(event.clientY - start.y)) step(dx < 0 ? 1 : -1);
    }

    const { cardW, cardH, gap } = geometry(width);
    const buttonClass = `inline-flex h-11 w-11 items-center justify-center rounded-lg border border-input bg-card text-foreground transition-colors hover:bg-accent ${FOCUS}`;

    return (
        <section
            ref={rootRef}
            aria-roledescription="carousel"
            aria-label={label}
            onMouseEnter={() => setHover(true)}
            onMouseLeave={() => setHover(false)}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            className="w-full"
        >
            <div
                data-testid="carousel-stage"
                data-active={index}
                data-autoplay={auto ? 'true' : 'false'}
                onPointerDown={onPointerDown}
                onPointerUp={onPointerUp}
                onPointerCancel={() => { dragStart.current = null; }}
                className="relative w-full select-none overflow-hidden"
                style={{ height: cardH + 48, perspective: '1400px', perspectiveOrigin: '50% 40%', touchAction: 'pan-y' }}
            >
                <ul className="m-0 list-none p-0" aria-live={auto ? 'off' : 'polite'}>
                    {cards.map((card, i) => {
                        const o = offsets[i];
                        const abs = Math.abs(o);
                        const x = o * gap;
                        const y = abs * abs * 6;
                        const z = -abs * 110;
                        const rot = o * 30;
                        const hidden = jumped[i];
                        return (
                            <li
                                key={card.id}
                                role="group"
                                aria-roledescription="slide"
                                aria-label={`${i + 1} of ${n}: ${card.label}`}
                                data-offset={o}
                                className="absolute left-1/2 top-4"
                                style={{
                                    width: cardW,
                                    height: cardH,
                                    marginLeft: -cardW / 2,
                                    zIndex: 10 - Math.round(abs * 2),
                                    transform: `translate3d(${x}px, ${y}px, ${z}px) rotateY(${rot}deg)`,
                                    opacity: hidden ? 0 : 1,
                                    transition: hidden
                                        ? 'none'
                                        : 'transform 700ms cubic-bezier(0.22, 1, 0.36, 1), opacity 400ms cubic-bezier(0.22, 1, 0.36, 1)',
                                }}
                            >
                                {card.node}
                            </li>
                        );
                    })}
                </ul>
            </div>
            <div
                role="toolbar"
                aria-label={`${label} controls`}
                aria-orientation="horizontal"
                onKeyDown={onKeyDown}
                className="flex items-center justify-center gap-3"
            >
                <button type="button" aria-label="Previous card" onClick={() => step(-1)} className={buttonClass}>
                    <ChevronLeft size={18} strokeWidth={1.5} aria-hidden="true" />
                </button>
                <span className="min-w-12 text-center text-sm tabular-nums text-muted-foreground" data-testid="carousel-status">
                    {index + 1} / {n}
                </span>
                <button type="button" aria-label="Next card" onClick={() => step(1)} className={buttonClass}>
                    <ChevronRight size={18} strokeWidth={1.5} aria-hidden="true" />
                </button>
                {reduce ? null : (
                    <button
                        type="button"
                        aria-label="Pause rotation"
                        aria-pressed={paused}
                        onClick={() => setPaused((v) => !v)}
                        className={buttonClass}
                    >
                        {paused
                            ? <Play size={16} strokeWidth={1.5} aria-hidden="true" />
                            : <Pause size={16} strokeWidth={1.5} aria-hidden="true" />}
                    </button>
                )}
            </div>
        </section>
    );
}
