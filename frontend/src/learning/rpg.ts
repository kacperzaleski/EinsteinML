// Owner: B. Types + fetch helpers for /api/rpg/* (B-only endpoints, so they live here, not in shared/).

export type Stat = "INT" | "WIS" | "ARC" | "CUN" | "VIT" | "CRF";
export type Rarity = "common" | "uncommon" | "rare" | "epic" | "legendary";

export interface Specialization { id: string; name: string; focus: string; concept_ids: string[]; perk: string; course_names: string[] }
export type TalentEffect = "xp_class" | "xp_spec" | "reveal" | "rarity_up";
export interface Talent { id: string; name: string; level: number; effect: TalentEffect; description: string }
export interface HeroClass {
  id: string; name: string; track: string; description: string;
  focus_domains: string[]; main_stat: Stat; color: string;
  role: string; weapon: string; specs: Specialization[]; talents: Talent[];
}
export interface PersonalityQuestion { question: string; answers: { text: string; class_id: string }[] }
export interface ClassesResponse { classes: HeroClass[]; quiz: PersonalityQuestion[]; stat_names: Record<Stat, string> }

export interface Item {
  id: string; concept_id: string; name: string; kind: "weapon" | "armor" | "trinket" | "tome" | "potion";
  rarity: Rarity; flavor: string; stat: Stat;
}
export interface Character { name: string; class_id: string; spec_id: string | null; created: string }
export interface Profile {
  character: Character | null; hero_class: HeroClass | null;
  level: number; xp: number; xp_into_level: number; xp_for_next: number;
  stats: Record<Stat, number>; items: Item[]; position: string | null; quests: string[];
  spec: Specialization | null; talents_unlocked: string[]; revealed_domains: string[]; streak_days: number;
}

export const RARITY_COLOR: Record<Rarity, string> = {
  common: "#c9c9d6", uncommon: "#5fd068", rare: "#4ea8de", epic: "#b46ef0", legendary: "#f2c14e",
};
export const KIND_ICON: Record<Item["kind"], string> = { weapon: "⚔", armor: "🛡", trinket: "◆", tome: "📕", potion: "⚗" };

async function req<R>(path: string, init?: RequestInit): Promise<R> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export const rpgApi = {
  classes: () => req<ClassesResponse>("/rpg/classes"),
  profile: () => req<Profile>("/rpg/profile"),
  items: () => req<Item[]>("/rpg/items"),
  createCharacter: (name: string, class_id: string, spec_id?: string) =>
    req<Profile>("/rpg/character", { method: "POST", body: JSON.stringify({ name, class_id, spec_id }) }),
  setSpec: (spec_id: string) => req<Profile>("/rpg/spec", { method: "PUT", body: JSON.stringify({ spec_id }) }),
};
