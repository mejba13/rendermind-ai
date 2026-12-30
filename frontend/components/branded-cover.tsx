"use client";

import { useEffect, useRef, useState } from "react";
import { PAGE, PLAY } from "@/components/mark";

// The studio colours. A canvas cannot read the CSS names.
const INK = "#0a0605";
const TEXT = "#faf6f3";
const EMBER = "#ff7a3d";
const COLUMN = 960; // width of the words, so they never touch the person

/** The same teacher twice: the 3D host from the videos, or the real photo. Both were cut out once and saved. */
const PEOPLE = {
  host: { src: "/brand/host.webp", x: 960, y: 20, width: 1050 },
  photo: { src: "/brand/teacher-photo.webp", x: 590, y: 26, width: 1532 },
};
export type Person = keyof typeof PEOPLE;
const pictures: Partial<Record<Person, HTMLImageElement>> = {};

/** Fills the lines evenly, so no line ends with one lonely word. */
function wrap(ctx: CanvasRenderingContext2D, words: string[], limit: number): string[] {
  const lines = [""];
  for (const word of words) {
    const next = `${lines[lines.length - 1]} ${word}`.trim();
    if (lines[lines.length - 1] && ctx.measureText(next).width > limit) lines.push(word);
    else lines[lines.length - 1] = next;
  }
  return lines;
}

function balanced(ctx: CanvasRenderingContext2D, words: string[], limit: number): string[] {
  let best = wrap(ctx, words, limit);
  for (let width = limit - 20; width > 200; width -= 20) {
    const tighter = wrap(ctx, words, width);
    if (tighter.length > best.length || tighter.some((line) => ctx.measureText(line).width > width)) break;
    best = tighter;
  }
  return best;
}

function drawWords(ctx: CanvasRenderingContext2D, title: string, font: string) {
  const words = title.trim().split(/\s+/);
  ctx.save();
  ctx.fillStyle = TEXT;
  for (let size = 232; ; size -= 4) {
    ctx.font = `700 ${size}px ${font}`;
    ctx.letterSpacing = `${-0.02 * size}px`;
    const lines = balanced(ctx, words, COLUMN);
    const step = size * 1.03;
    const fits = lines.length * step <= 680 && lines.every((line) => ctx.measureText(line).width <= COLUMN);
    if (!fits && size > 72) continue;
    // Slightly smaller words are better than one short word alone on the last line.
    const widest = Math.max(...lines.map((line) => ctx.measureText(line).width));
    if (size > 170 && lines.length > 1 && ctx.measureText(lines[lines.length - 1]).width < widest * 0.55) continue;
    const visible = lines.slice(0, Math.floor(680 / step));
    if (visible.length < lines.length) visible[visible.length - 1] += "…";
    visible.forEach((line, i) => ctx.fillText(line, 72, 556 + (i + 0.5 - visible.length / 2) * step + size * 0.34, COLUMN));
    break;
  }
  ctx.restore();
}

async function draw(canvas: HTMLCanvasElement, title: string, words?: string | null, person: Person = "host") {
  const { src, x, y, width } = PEOPLE[person];
  const picture = (pictures[person] ??= Object.assign(new Image(), { src }));
  const font = getComputedStyle(document.body).fontFamily;
  await Promise.all([picture.decode(), ...[600, 700].map((weight) => document.fonts.load(`${weight} 64px ${font}`))]);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Thumbnail canvas unavailable");
  ctx.setTransform(canvas.width / 1920, 0, 0, canvas.height / 1080, 0, 0);
  ctx.imageSmoothingQuality = "high";
  ctx.fillStyle = INK;
  ctx.fillRect(0, 0, 1920, 1080);
  const glow = ctx.createRadialGradient(1440, 520, 60, 1440, 520, 900);
  glow.addColorStop(0, "#ff8a4c");
  glow.addColorStop(0.38, "#e8500f");
  glow.addColorStop(0.7, "#5e1d06");
  glow.addColorStop(1, `${INK}00`);
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 1920, 1080);
  const shade = ctx.createLinearGradient(700, 0, 1300, 0);
  shade.addColorStop(0, INK);
  shade.addColorStop(1, `${INK}00`);
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, 1300, 1080);
  ctx.drawImage(picture, x, y, width, (width * picture.height) / picture.width);

  const part = title.match(/^(.+), part (\d+) of (\d+)$/i);
  ctx.save();
  ctx.translate(58, 44);
  ctx.scale(4.4, 4.4);
  ctx.fillStyle = TEXT;
  ctx.fill(new Path2D(PAGE));
  ctx.fillStyle = EMBER;
  ctx.fill(new Path2D(PLAY));
  ctx.restore();
  ctx.fillStyle = TEXT;
  ctx.font = `600 ${part ? 84 : 64}px ${font}`;
  ctx.fillText(part ? `Part ${part[2]}` : "RenderMind AI", 196, part ? 135 : 128);
  drawWords(ctx, words || (part?.[1] ?? title), font);

  // YouTube puts the length of the video in the lower right corner, so nothing important goes there.
  ctx.fillStyle = EMBER;
  ctx.fillRect(76, 956, 9, 72);
  ctx.fillStyle = TEXT;
  ctx.font = `600 60px ${font}`;
  ctx.fillText("Engr Mejba Ahmed", 112, 1013);
}

/** The thumbnail as a player poster, so a video never shows a blank picture before it plays. */
export function usePoster(title: string | undefined, words?: string | null) {
  const [poster, setPoster] = useState<{ title: string; url: string }>();
  useEffect(() => {
    if (!title) return;
    let current = true;
    const canvas = document.createElement("canvas");
    canvas.width = 1280;
    canvas.height = 720;
    draw(canvas, title, words)
      .then(() => current && setPoster({ title, url: canvas.toDataURL("image/jpeg", 0.9) }))
      .catch(() => undefined); // Without a poster the player shows the first frame.
    return () => {
      current = false;
    };
  }, [title, words]);
  return poster && poster.title === title ? poster.url : undefined;
}

/** `words` are the few thumbnail words an agent wrote. Without them the cover shows the title. */
export function BrandedCover({ title, words, person = "host", onExport, onError }: {
  title: string;
  words?: string | null;
  person?: Person;
  onExport?: (url: string) => void;
  onError?: (error: unknown) => void;
}) {
  const full = Boolean(onExport);
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      void draw(canvas, title, words, person).then(() => {
        if (ref.current === canvas) onExport?.(canvas.toDataURL("image/jpeg", 0.95));
      }).catch(error => {
        if (ref.current === canvas) onError?.(error);
      });
    }, { rootMargin: "800px" });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [title, words, person, onExport, onError]);
  return (
    <canvas key={`${title} ${words} ${person}`} ref={ref} width={full ? 1920 : 768} height={full ? 1080 : 432} className="block aspect-video w-full bg-ink" role="img" aria-label={`${title}, with Engr Mejba Ahmed`} />
  );
}
