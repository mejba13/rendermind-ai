"use client";

import { useEffect, useRef, useState } from "react";

let source: HTMLImageElement | undefined;
let logo: HTMLImageElement | undefined;

function drawBrand(ctx: CanvasRenderingContext2D, image: HTMLImageElement, font: string, part: RegExpMatchArray | null) {
  // Recompose the stacked logo horizontally to leave room for the lesson title.
  ctx.fillStyle = "#000";
  ctx.beginPath();
  ctx.roundRect(88, 68, 534, 112, 24);
  ctx.fill();
  ctx.drawImage(image, 538, 160, 490, 528, 113, 82, 78, 84);
  ctx.drawImage(image, 170, 716, 1200, 146, 210, 100, 384, 47);
  if (part) {
    ctx.fillStyle = "white";
    ctx.font = `600 64px ${font}`;
    ctx.fillText(`Part ${part[2]} of ${part[3]}`, 678, 146, 490);
  }
}

async function draw(canvas: HTMLCanvasElement, title: string, words?: string | null) {
  if (!source) {
    source = new Image();
    source.src = "/mejba-original.png";
  }
  if (!logo) {
    logo = new Image();
    logo.src = "/brand/rendermind-ai.png";
  }
  const font = getComputedStyle(document.body).fontFamily;
  await Promise.all([source.decode(), logo.decode(), ...[500, 600, 700].map(weight => document.fonts.load(`${weight} 64px ${font}`))]);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Thumbnail canvas unavailable");
  ctx.setTransform(canvas.width / 1920, 0, 0, canvas.height / 1080, 0, 0);
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(source, 0, 0, 1920, 1920 * source.height / source.width);

  // The source has an embedded nameplate. Keep the text column opaque over that region.
  const shade = ctx.createLinearGradient(0, 0, 1460, 0);
  shade.addColorStop(0, "#210c4b");
  shade.addColorStop(0.73, "#592094");
  shade.addColorStop(1, "#59209400");
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, 1460, 1080);
  const glow = ctx.createRadialGradient(0, 850, 0, 0, 850, 1160);
  glow.addColorStop(0, "#9e31cd99");
  glow.addColorStop(1, "#9e31cd00");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 1160, 850);

  const part = title.match(/^(.+), part (\d+) of (\d+)$/i);
  drawBrand(ctx, logo, font, part);
  drawTitle(ctx, words || (part?.[1] ?? title), font);

  ctx.fillStyle = "#140b29";
  ctx.fillRect(0, 818, 1920, 262);
  ctx.fillStyle = "#bb86ff";
  ctx.fillRect(88, 879, 9, 145);
  ctx.fillStyle = "#fff";
  ctx.font = `700 82px ${font}`;
  ctx.fillText("Engr Mejba Ahmed", 136, 931);
  ctx.fillStyle = "#e5d9f9";
  ctx.font = `500 62px ${font}`;
  ctx.fillText("AI Engineer & Software Engineer", 136, 1018, 982);
  ctx.fillStyle = "#f1caff";
  ctx.textAlign = "right";
  ctx.font = `600 58px ${font}`;
  ctx.fillText("https://www.mejba.me/", 1832, 1018, 670);
  ctx.textAlign = "left";
}

function drawTitle(ctx: CanvasRenderingContext2D, title: string, font: string) {
  const width = 1150;
  const words = title.trim().split(/\s+/);
  ctx.fillStyle = "white";
  ctx.save();
  ctx.translate(84, 497);
  for (let size = 164; size >= 60; size -= 4) {
    ctx.font = `700 ${size}px ${font}`;
    ctx.letterSpacing = `${-0.008 * size}px`;
    const lines = [""];
    for (const word of words) {
      const last = lines.length - 1;
      const next = (lines[last] + " " + word).trim();
      if (lines[last] && ctx.measureText(next).width > width) lines.push(word);
      else lines[last] = next;
    }
    if (size > 132 && lines.length > 1 && ctx.measureText(lines[lines.length - 1]).width < width / 3) continue;
    const step = size * 1.07;
    if (size > 60 && (lines.length * step > 510 || lines.some(line => ctx.measureText(line).width > width))) continue;
    const visible = lines.slice(0, Math.floor(510 / step));
    if (visible.length < lines.length) visible[visible.length - 1] += "…";
    visible.forEach((line, i) => ctx.fillText(line, 0, (i + 0.5 - visible.length / 2) * step + size * 0.34, width));
    break;
  }
  ctx.restore();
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
export function BrandedCover({ title, words, onExport, onError }: {
  title: string;
  words?: string | null;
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
      void draw(canvas, title, words).then(() => {
        if (ref.current === canvas) onExport?.(canvas.toDataURL("image/jpeg", 0.95));
      }).catch(error => {
        if (ref.current === canvas) onError?.(error);
      });
    }, { rootMargin: "800px" });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [title, words, onExport, onError]);
  return (
    <canvas key={`${title} ${words}`} ref={ref} width={full ? 1920 : 768} height={full ? 1080 : 432} className="block aspect-video w-full bg-[#39126b]" role="img" aria-label={`${title} — Engr Mejba Ahmed, AI Engineer & Software Engineer, https://www.mejba.me/`} />
  );
}
