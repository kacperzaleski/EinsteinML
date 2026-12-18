// Owner: B. Tiny pixel-art sprites drawn from 8x8 character grids ("." = transparent).
import type { ReactElement } from "react";
// <SpriteDefs/> puts them in an SVG <defs>; draw with <use href="#spr-tree" .../>.

type Grid = string[];
type Palette = Record<string, string>;

const S: Record<string, [Grid, Palette]> = {
  tree: [["..GGGG..", ".GGGGGG.", "GGGgGGGG", "GGGGGgGG", ".GGGGGG.", "..GGGG..", "...bb...", "...bb..."],
    { G: "#3e8e41", g: "#5fb35f", b: "#6b4226" }],
  pine: [["...GG...", "..GGGG..", ".GGgGGG.", "..GGGG..", ".GGGGgG.", "GGgGGGGG", "...bb...", "...bb..."],
    { G: "#1f5a2c", g: "#2f7a3c", b: "#4a2e1a" }],
  mountain: [["........", "...WW...", "..WWwW..", "..RRRR..", ".RRrRRR.", ".RRRRrR.", "RRrRRRRR", "........"],
    { W: "#ffffff", w: "#d6d6e0", R: "#6e6e7e", r: "#5a5a68" }],
  house: [["...rr...", "..rrrr..", ".rrrrrr.", "rrrrrrrr", ".wwwwww.", ".wdwwgw.", ".wdwwww.", "........"],
    { r: "#b5432f", w: "#e8d8b0", d: "#6b4226", g: "#7fc8f8" }],
  tower: [["...p....", "..ppp...", "..PPP...", "..PwP...", "..PPP...", "..PwP...", ".PPPPP..", "........"],
    { p: "#e84a5f", P: "#a99bc4", w: "#3b2f5a" }],
  cactus: [["...g....", ".g.g....", ".ggg.g..", "...ggg..", "...g....", "...g....", "..ddd...", "........"],
    { g: "#4f8a3a", d: "#a8743a" }],
  crystal: [["...c....", "..cCc...", "..cCc.c.", ".ccCccC.", ".cCCccC.", "..cCc...", "........", "........"],
    { c: "#9be7ff", C: "#e0faff" }],
  mushroom: [["..rrrr..", ".rwrrwr.", "rrrrrrrr", "...ww...", "...ww...", "..wwww..", "........", "........"],
    { r: "#d64545", w: "#f4f1de" }],
  gear: [["..g..g..", ".gggggg.", "ggg..ggg", ".g....g.", ".g....g.", "ggg..ggg", ".gggggg.", "..g..g.."],
    { g: "#d9b38c" }],
  wave: [["........", "........", ".ww.....", "w..w..w.", "....ww..", "........", "........", "........"],
    { w: "#5b86c5" }],
  // landmarks, one per concept state
  castle: [["T.T..T.T", "TTT..TTT", "TTTTTTTT", "TTTwwTTT", "TTTwwTTT", "TTTddTTT", "TTTddTTT", "........"],
    { T: "#c9c9d6", w: "#4e5a8a", d: "#6b4226" }],
  flag: [["..pFFF..", "..pFFF..", "..pFF...", "..p.....", "..p.....", ".SSSS...", "SSSSSS..", "........"],
    { p: "#4a2e1a", F: "#f2c14e", S: "#9a9aa8" }],
  tent: [["...t....", "..ttt...", ".ttdtt..", "tttdttt.", "ttdddtt.", "ttdddtt.", "........", "........"],
    { t: "#4ea8de", d: "#1b1b2f" }],
  quest: [["..rrrr..", ".rWWWWr.", ".rrWWrr.", "..rWWr..", "..rWWr..", "...rr...", "..rWWr..", "...rr..."],
    { r: "#e84a5f", W: "#fff3c4" }],
  ruin: [["........", "........", ".s...s..", ".s.s.s..", ".sssss..", "ssssssss", "........", "........"],
    { s: "#77778a" }],
  chest: [["........", ".bbbbbb.", "bggggggb", "bbbyybbb", "bbbyybbb", "bbbbbbbb", "........", "........"],
    { b: "#8a5a2b", g: "#c48a3f", y: "#f2c14e" }],
};

export const heroGrid: Grid = ["...hh...", "..hssh..", "...ss...", "..cccc..", ".cccccc.", "..cccc..", "..c..c..", "..b..b.."];
export const heroPalette = (robe: string): Palette => ({ h: "#4a2e1a", s: "#f1c27d", c: robe, b: "#2a2a2a" });

/** Pixel rects for one grid; runs of same-colored pixels in a row merge into one rect. */
export function SpriteRects({ grid, palette }: { grid: Grid; palette: Palette }) {
  const rects: ReactElement[] = [];
  grid.forEach((row, y) => {
    let x = 0;
    while (x < row.length) {
      const ch = row[x];
      let end = x + 1;
      while (end < row.length && row[end] === ch) end++;
      if (ch !== "." && palette[ch]) rects.push(<rect key={`${x},${y}`} x={x} y={y} width={end - x} height={1} fill={palette[ch]} />);
      x = end;
    }
  });
  return <>{rects}</>;
}

export function SpriteDefs({ heroColor }: { heroColor: string }) {
  return (
    <defs>
      {Object.entries(S).map(([id, [grid, pal]]) => (
        <symbol key={id} id={`spr-${id}`} viewBox="0 0 8 8" shapeRendering="crispEdges">
          <SpriteRects grid={grid} palette={pal} />
        </symbol>
      ))}
      <symbol id="spr-hero" viewBox="0 0 8 8" shapeRendering="crispEdges">
        <SpriteRects grid={heroGrid} palette={heroPalette(heroColor)} />
      </symbol>
    </defs>
  );
}

/** A standalone sprite as an inline <svg>, e.g. for the HUD portrait. */
export function Sprite({ grid, palette, size = 32 }: { grid: Grid; palette: Palette; size?: number }) {
  return (
    <svg width={size} height={size} viewBox={`0 0 ${grid[0].length} ${grid.length}`} shapeRendering="crispEdges" style={{ display: "block" }}>
      <SpriteRects grid={grid} palette={palette} />
    </svg>
  );
}

// Grandmaster Gradien, 16x16: the realm's Einstein-style sage. H/h wild white hair, b brows, F/f face,
// E eyes, U/u mustache, M mouth, T collar, C/c cardigan, k hand, B staff, O/o staff orb.
// Moods only swap palette colors (eyes, mouth, brows, orb glow).
export const grandmasterGrid: Grid = [
  ".H..h....h..H.o.",
  "HHHhFFFFh.HHHoOo",
  "HHHFFFFFFHHH..o.",
  "HHHFFFFFFHHHh.B.",
  "hHHbbFFbbHHh..B.",
  "HHHFEFFEFHHH..B.",
  "hHHFFffFFHHh..B.",
  ".hHUUUUUUHh...B.",
  "..huUMMUuh....B.",
  "...FFFFFF.....B.",
  "..CCTTTTCC...kB.",
  ".CCCCTTCCCCCCkB.",
  ".CCcCCTTCCcCC.B.",
  ".CCcCCCCCCcCC.B.",
  ".CCcCCCCCCcCC.B.",
  ".cccccccccccc.B.",
];
export type MentorMood = "idle" | "happy" | "proud" | "worried" | "wise";
const GM_BASE: Palette = {
  H: "#f4f1de", h: "#c9c3b0", b: "#d6d2c4", F: "#f1c27d", f: "#d9a066", E: "#1b1b2f",
  U: "#e8e4d8", u: "#b9b3a3", M: "#8a5a3b", T: "#f4f1de", C: "#7a5230", c: "#5e3d22",
  k: "#f1c27d", B: "#6b4226", O: "#9be7ff", o: "#4ea8de",
};
const GM_MOOD: Record<MentorMood, Palette> = {
  idle: {},
  wise: { O: "#e0faff", o: "#9be7ff" },
  happy: { M: "#d96b6b", O: "#fff3c4", o: "#f2c14e" },
  proud: { M: "#d96b6b", E: "#d9a066", O: "#f2c14e", o: "#f78154" }, // eyes closed in delight
  worried: { b: "#9a98a8", M: "#5a3b2a", O: "#b46ef0", o: "#6d5a8c" },
};
export const grandmasterPalette = (mood: MentorMood): Palette => ({ ...GM_BASE, ...GM_MOOD[mood] });
