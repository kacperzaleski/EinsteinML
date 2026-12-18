// Owner: B. App header: Einstein's portrait + the game title.
import { Sprite, grandmasterGrid, grandmasterPalette } from "./sprites";
import "./game.css";

export default function Brand() {
  return (
    <div className="brand">
      <div className="portrait"><Sprite grid={grandmasterGrid} palette={grandmasterPalette("idle")} size={44} /></div>
      <div>
        <h1 id="app-title">Einstein<b>ML</b></h1>
        <div className="tag">JKU AI · learn it, explain it, master it</div>
      </div>
    </div>
  );
}
