// The tool's actual work: SVG title cards, optionally over a background image.

export const PRICE = 3; // tokens a card

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const STYLES = [
  { name: "classic", font: "Georgia, serif", color: "#f4efe6", shade: 0.45, y: 50 },
  { name: "lower-third", font: "Helvetica, Arial, sans-serif", color: "#ffffff", shade: 0.25, y: 82 },
  { name: "noir", font: "'Courier New', monospace", color: "#e8e8e8", shade: 0.7, y: 50 },
  { name: "bold", font: "Impact, 'Arial Black', sans-serif", color: "#ffd23f", shade: 0.35, y: 50 },
];

export function titleCard(text: string, style = STYLES[0], background?: { data: string; type: string }) {
  const bg = background
    ? `<image href="data:${background.type};base64,${background.data}" width="1920" height="1080" preserveAspectRatio="xMidYMid slice"/>`
    : `<rect width="1920" height="1080" fill="#0b0d10"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">
${bg}<rect width="1920" height="1080" fill="#000" opacity="${style.shade}"/>
<text x="960" y="${style.y}%" fill="${style.color}" font-family="${esc(style.font)}" font-size="120"
 text-anchor="middle" dominant-baseline="middle">${esc(text)}</text></svg>`;
}
