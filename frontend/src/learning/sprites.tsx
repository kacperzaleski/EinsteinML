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

// Class heroes, 16x16 like Einstein: chibi proportions, class headgear and signature weapon.
// Shared letters: S/s skin, E/e eyes, m mouth, K/C/c clothes, b belt, P/p legs, O boots.
const HERO_COMMON: Palette = {"S": "#f1c27d", "s": "#d9a066", "E": "#1b1b2f", "e": "#ffffff", "m": "#b5654a", "P": "#4a3b2a", "p": "#2a2118", "O": "#3b2a1a", "b": "#6b4226"};
const HERO_SPRITES: Record<string, { grid: Grid; palette: Palette }> = {
  sage: {
    grid: [
      ".......A......w.",
      "......AAa....wGw",
      ".....AAAAa....w.",
      "....LAAAAAa...W.",
      "...LAAAAAAAa..W.",
      "...ASSSSSSSSa.W.",
      "...ASeESSeESa.W.",
      "...asSSmmSSsa.W.",
      "....assssssa..W.",
      "....KCCCCCCc..W.",
      "...SKCCCCCCcSSW.",
      "...sCCCbbCCcs.W.",
      "....CCCCCCCc..W.",
      "....CCCCCCCc..W.",
      "....CCCCCCcc..W.",
      "...OOO...OOO..W.",
    ],
    palette: {"A": "#f2c14e", "a": "#b08a2e", "L": "#fff3c4", "C": "#e8c15a", "c": "#b08a2e", "K": "#fff3c4", "W": "#8a5a2b", "w": "#4ea8de", "G": "#e0faff"},
  },
  neuromancer: {
    grid: [
      "......aAAa......",
      ".....aAAAAa.....",
      "....aAAAAAAa....",
      "...aAALAAAAAa...",
      "...AAAAAAAAAA.w.",
      "...AssssssssAwGw",
      "...AsgGssgGsA.w.",
      "...AssssssssA...",
      "....AssssssA....",
      "....KCCCCCCc....",
      "...SKCCCCCCcSS..",
      "...sCCCbbCCcss..",
      "....CCCCCCCc....",
      "....PPPp.PPp....",
      "....PPp..PPp....",
      "...OOO...OOO....",
    ],
    palette: {"A": "#3b2f5a", "a": "#251d3a", "L": "#6d5a8c", "s": "#7a5a6a", "g": "#b46ef0", "G": "#f0d8ff", "C": "#6d3fa0", "c": "#4a2a70", "K": "#b46ef0", "b": "#f2c14e", "w": "#b46ef0"},
  },
  seer: {
    grid: [
      "....hHHHHHHh..w.",
      "...hHHHHHHHHhwGw",
      "...HHHHHHHHHH.w.",
      "...AAAAgAAAAA.W.",
      "...HSSSSSSSSH.W.",
      "...HSeESSeESH.W.",
      "...HsSSmmSSsH.W.",
      "...hHssssssHh.W.",
      "....h......h..W.",
      "....KCCCCCCc..W.",
      "...SKCCCCCCcSSW.",
      "...sCCCbbCCcs.W.",
      "....CCCCCCCc..W.",
      "....CCCCCCCc..W.",
      "....CCCCCCcc..W.",
      "...OOO...OOO..W.",
    ],
    palette: {"H": "#e8e4d8", "h": "#b9b3a3", "A": "#f2c14e", "g": "#4ea8de", "C": "#4ea8de", "c": "#2f7bb0", "K": "#9be7ff", "b": "#f2c14e", "W": "#c9c9d6", "w": "#9be7ff", "G": "#ffffff"},
  },
  summoner: {
    grid: [
      "..L.........L...",
      "..LL.aAAa..LL...",
      "...LaAAAAAaL....",
      "...AAAAAAAAAA...",
      "..aAAAAAAAAAAa..",
      "...hSSSSSSSSh...",
      "...hSeESSeESh...",
      "...hsSSmmSSsh...",
      "....ssssssss....",
      "....KCCCCCCc....",
      "...SKCCCCCCcWWW.",
      "...sCCCbbCCcWwW.",
      "....CCCCCCCcWWW.",
      "....PPPp.PPp....",
      "....PPp..PPp....",
      "...OOO...OOO....",
    ],
    palette: {"L": "#f4f1de", "A": "#e84a5f", "a": "#a83242", "h": "#2a2a2a", "C": "#e84a5f", "c": "#a83242", "K": "#f4f1de", "b": "#f2c14e", "W": "#4a2e1a", "w": "#f2c14e"},
  },
  alchemist: {
    grid: [
      "....h.hh.h......",
      "...hHHHHHHHh....",
      "...HHHHHHHHHH...",
      "...AgGAAAAgGA...",
      "...HSSSSSSSSH...",
      "...HSeESSeESH...",
      "...HsSSmmSSsH...",
      "....ssssssss....",
      "......SS........",
      "....KCCCCCCc.W..",
      "...SKCCCCCCcSwq.",
      "...sCCCbbCCcsqQ.",
      "....CCCCCCCc.qq.",
      "....PPPp.PPp....",
      "....PPp..PPp....",
      "...OOO...OOO....",
    ],
    palette: {"H": "#6b4226", "h": "#4a2e1a", "A": "#4a2e1a", "g": "#9be7ff", "G": "#e0faff", "C": "#5fd068", "c": "#3e8e41", "K": "#f4f1de", "W": "#c9a06b", "w": "#e0faff", "q": "#5fd068", "Q": "#b8ffb8"},
  },
  artificer: {
    grid: [
      ".....LAAAa......",
      "....LAAAAAAa....",
      "...LAAAAAAAAaWWW",
      "...aaaaaaaaaaWWW",
      "...aSSSSSSSSaWWW",
      "...aSeESSeESa.w.",
      "...asSSmmSSsa.w.",
      "....ssssssss..w.",
      "......SS......w.",
      "....KCCCCCCc..w.",
      "...SKCCCCCCcSSw.",
      "...sCCCbbCCcs.w.",
      "....CCCCCCCc..w.",
      "....PPPp.PPp....",
      "....PPp..PPp....",
      "...OOO...OOO....",
    ],
    palette: {"L": "#d6d6e0", "A": "#9a9aa8", "a": "#6e6e7e", "C": "#f78154", "c": "#c45a32", "K": "#f4c09a", "b": "#4a2e1a", "W": "#8d8d9b", "w": "#8a5a2b"},
  },
};
/** The hero sprite for a class id (falls back to the Rune Sage for unknown ids). */
export function heroSprite(classId: string | undefined): { grid: Grid; palette: Palette } {
  const h = HERO_SPRITES[classId ?? ""] ?? HERO_SPRITES.sage;
  return { grid: h.grid, palette: { ...HERO_COMMON, ...h.palette } };
}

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

export function SpriteDefs({ heroClass }: { heroClass?: string }) {
  const hero = heroSprite(heroClass);
  return (
    <defs>
      {Object.entries(S).map(([id, [grid, pal]]) => (
        <symbol key={id} id={`spr-${id}`} viewBox="0 0 8 8" shapeRendering="crispEdges">
          <SpriteRects grid={grid} palette={pal} />
        </symbol>
      ))}
      <symbol id="spr-hero" viewBox="0 0 16 16" shapeRendering="crispEdges">
        <SpriteRects grid={hero.grid} palette={hero.palette} />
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
