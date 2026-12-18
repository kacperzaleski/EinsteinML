import type { ScreenId } from "../App";

/** Optional context passed when opening a screen, e.g. navigate("interview", { conceptId: "pca" }). */
export interface ScreenParams { conceptId?: string; assignmentId?: string; question?: string }

export interface ScreenProps {
  navigate: (s: ScreenId, params?: ScreenParams) => void;
  params: ScreenParams;
}
