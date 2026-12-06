import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

export default function globalSetup(): void {
  const dir = join(process.env.LACS_E2E_DIR as string, "fixtures");
  mkdirSync(dir, { recursive: true });
  const ff = (...args: string[]) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...args]);
  ff("-f", "lavfi", "-i", "color=c=red:s=320x568", "-frames:v", "1", join(dir, "red.png"));
  ff("-f", "lavfi", "-i", "color=c=blue:s=320x568", "-frames:v", "1", join(dir, "blue.png"));
  ff("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ar", "44100", "-ac", "1", join(dir, "voice.wav"));
  ff("-f", "lavfi", "-i", "sine=frequency=880:duration=0.5", "-ar", "44100", "-ac", "1", join(dir, "sfx.wav"));
}
