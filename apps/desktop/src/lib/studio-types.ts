export type Approval = "draft" | "in_review" | "approved";
export type Format = "short" | "mid" | "long";
export type Platform = "tiktok" | "youtube" | "facebook" | "other";

export interface ChannelFull {
  id: string; name: string; slug: string | null; tagline: string; language: string; market: string;
  description: string; audience: string; platforms: string[]; content_pillars: string[]; visual_style: string;
  publishing_settings: string; notes: string; archived_at: string | null; created_at: string; updated_at: string;
}
export interface PlatformAccount {
  id: string; channel_id: string; platform: Platform; username: string; platform_user_id: string | null;
  profile_url: string | null; status: "proposed" | "claimed" | "verified" | "unavailable";
}
export interface Overview {
  channel_id: string; series_count: number; character_count: number; approved_character_count: number;
  location_count: number; pillar_count: number; episode_count: number; episodes_by_status: Record<string, number>;
  accounts: PlatformAccount[]; brand_version: number;
}
export interface Swatch { name: string; hex: string; role: string }
export interface Brand {
  id: string; channel_id: string; version: number; is_current: boolean; positioning: string; personality: string[];
  brand_voice: string; tone_of_voice: string; brand_story: string; color_palette: Swatch[]; typography: string;
  visual_rules: string; logo_direction: string; avatar_direction: string; banner_direction: string;
  intro_outro_direction: string; logo_status: Approval; avatar_status: Approval; banner_status: Approval; created_at: string;
}
export interface Pillar {
  id: string; channel_id: string; slug: string; name: string; objective: string; audience: string; themes: string[];
  storytelling_formula: string; examples: string[]; frequency: string; series_potential: string; position: number;
  archived_at: string | null;
}
export interface Series {
  id: string; channel_id: string; slug: string; name: string; tagline: string; description: string; world_setting: string;
  target_audience: string; format: Format; status: "active" | "paused" | "ended"; archived_at: string | null; episode_count: number;
}
export interface Reference {
  id: string; character_id: string; kind: string; label: string; original_name: string; size_bytes: number;
  width: number | null; height: number | null; approval_status: "draft" | "approved" | "rejected"; is_primary: boolean;
  character_version: number; notes: string; created_at: string; missing: boolean;
}
export interface Character {
  id: string; channel_id: string; code: string; display_name: string; role: string; gender: string; age_range: string;
  description: string; personality: string; appearance: string; outfit: string; voice_profile: string; behavior: string;
  facial_expressions: string; body_language: string; positive_traits: string[]; flaws: string[]; catchphrases: string[];
  prompt_template: string; negative_prompt: string; version: number; approval_status: Approval; archived_at: string | null;
  references: Reference[];
}
export interface Relationship {
  id: string; channel_id: string; from_character_id: string; to_character_id: string; relation_type: string;
  description: string; dynamics: string;
}
export interface Location {
  id: string; channel_id: string; series_id: string | null; code: string; name: string; description: string;
  architecture: string; colors: string; props: string[]; lighting: string; camera_angles: string;
  typical_characters: string[]; consistency_rules: string; position: number; archived_at: string | null;
}
export interface Shot { shot_type: string; camera: string; description: string; duration: number | null }
export interface DialogueLine { id?: string; character_id: string | null; speaker_label: string; line: string; emotion: string; action_note: string; position?: number }
export interface EpScene {
  id: string; episode_id: string; position: number; title: string; location_id: string | null; summary: string;
  action: string; duration_seconds: number; storyboard: string; shots: Shot[]; sound_notes: string; dialogue: DialogueLine[];
}
export interface Episode {
  id: string; channel_id: string; series_id: string; number: number; title: string; logline: string; premise: string;
  pillar_id: string | null; main_conflict: string; platform: Platform; format: Format; target_duration_seconds: number;
  status: string; review_status: string; export_status: string; project_id: string | null; archived_at: string | null;
  created_at: string; updated_at: string; character_ids: string[]; location_ids: string[]; scene_count: number;
}
export interface EpisodeDetail extends Episode {
  hook: string; context: string; conflict: string; escalation: string; climax: string; payoff: string; ending: string;
  next_tease: string; script: string; storyboard_notes: string; asset_requirements: string; voice_requirements: string;
  sound_requirements: string; scenes: EpScene[]; status_events: { from_status: string | null; to_status: string; note: string; at: string }[];
}
export interface ChecklistItem { key: string; label: string; done: boolean; detail: string }

export const EPISODE_STATUSES = [
  ["idea", "Idea"], ["brief", "Brief"], ["script_draft", "Script Draft"], ["script_approved", "Script Approved"],
  ["storyboard", "Storyboard"], ["assets", "Assets"], ["production", "Production"], ["editing", "Editing"],
  ["review", "Review"], ["completed", "Completed"], ["published", "Published"],
] as const;
export const statusLabel = (s: string) => EPISODE_STATUSES.find(([k]) => k === s)?.[1] ?? s;
