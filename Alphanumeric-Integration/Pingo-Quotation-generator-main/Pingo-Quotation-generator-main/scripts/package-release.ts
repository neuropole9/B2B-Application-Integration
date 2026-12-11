import { createHash } from "node:crypto";
import { mkdir, readFile, rm, cp, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { spawn } from "node:child_process";

const outputs = join(process.cwd(), "outputs");
await mkdir(outputs, { recursive: true });

const archive = join(outputs, "alpha-quote-studio-0.9.0-rc.1.zip");
const staging = join(process.cwd(), "work", "release-staging");
await rm(staging, { recursive: true, force: true });
await mkdir(staging, { recursive: true });

const entries = [
  "package.json",
  "pnpm-lock.yaml",
  "pnpm-workspace.yaml",
  ".npmrc",
  "index.html",
  "tsconfig.json",
  "vite.config.ts",
  ".env.example",
  "public",
  "src",
  "supabase",
  "docs",
  "scripts",
  "dist"
];

for (const entry of entries) {
  await cp(join(process.cwd(), entry), join(staging, entry), { recursive: true });
}

await new Promise<void>((resolve, reject) => {
  const command = process.platform === "win32" ? "powershell" : "zip";
  const args =
    process.platform === "win32"
      ? [
          "-NoProfile",
          "-Command",
          `[System.IO.File]::Delete('${archive.replaceAll("\\", "\\\\")}'); Add-Type -AssemblyName System.IO.Compression.FileSystem; [System.IO.Compression.ZipFile]::CreateFromDirectory('${staging.replaceAll("\\", "\\\\")}', '${archive.replaceAll("\\", "\\\\")}')`
        ]
      : ["-r", archive, "."];
  const options = process.platform === "win32" ? { stdio: "inherit" as const, shell: false } : { stdio: "inherit" as const, shell: false, cwd: staging };
  const child = spawn(command, args, options);
  child.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`Archive failed with ${code}`))));
});

const data = await readFile(archive);
const sha = createHash("sha256").update(data).digest("hex");
await writeFile(join(outputs, "alpha-quote-studio-0.9.0-rc.1.sha256.txt"), `${sha}  alpha-quote-studio-0.9.0-rc.1.zip\n`);
console.log(`SHA-256 ${sha}`);
