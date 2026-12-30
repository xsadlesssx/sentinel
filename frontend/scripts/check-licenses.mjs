// Prüft die Lizenzen der installierten Pakete gegen eine Sperrliste (CLAUDE.md, Regel 7).
// Aufruf: node scripts/check-licenses.mjs          Laufzeit-Abhängigkeiten (Standard, für das Produkt)
//         node scripts/check-licenses.mjs --all    alle installierten Pakete inkl. Entwicklungswerkzeuge
// Beendet sich mit Code 1, wenn eine verbotene oder unbekannte Lizenz gefunden wird.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

// GPL-Familie (auch LGPL, damit jede Ausnahme bewusst geprüft wird), AGPL, SSPL, BUSL.
const FORBIDDEN = /\b(A?GPL|LGPL|SSPL|BUSL)\b|Commons Clause/i;
const includeDev = process.argv.includes("--all");

/** Liest die Lizenz aus einem package.json. Mehrere Lizenzen werden mit " OR " verbunden. */
function licenseOf(manifest) {
  if (typeof manifest.license === "string") return manifest.license;
  if (manifest.license && typeof manifest.license.type === "string") return manifest.license.type;
  if (Array.isArray(manifest.licenses)) {
    return manifest.licenses.map((l) => (typeof l === "string" ? l : l.type)).join(" OR ");
  }
  return "UNBEKANNT";
}

/** Alle installierten Pakete unter node_modules, auch verschachtelte. */
function* installedPackages(nodeModulesDir) {
  if (!fs.existsSync(nodeModulesDir)) return;
  for (const entry of fs.readdirSync(nodeModulesDir)) {
    if (entry.startsWith(".")) continue;
    const entryPath = path.join(nodeModulesDir, entry);
    if (entry.startsWith("@")) {
      for (const scoped of fs.readdirSync(entryPath)) {
        yield* packageAt(path.join(entryPath, scoped));
      }
    } else {
      yield* packageAt(entryPath);
    }
  }
}

function* packageAt(packageDir) {
  const manifestPath = path.join(packageDir, "package.json");
  if (!fs.existsSync(manifestPath)) return;
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  yield [`${manifest.name}@${manifest.version}`, licenseOf(manifest)];
  yield* installedPackages(path.join(packageDir, "node_modules"));
}

/** Laufzeit-Abhängigkeiten über npm ls. Pakete ohne Installation (z. B. andere Plattformen) fallen weg. */
function productionPackages() {
  const npmCli = process.env.npm_execpath;
  const command = npmCli ? process.execPath : "npm";
  const args = npmCli ? [npmCli, "ls", "--omit=dev", "--all", "--json"] : ["ls", "--omit=dev", "--all", "--json"];
  const result = spawnSync(command, args, {
    encoding: "utf8",
    shell: !npmCli && process.platform === "win32",
    maxBuffer: 64 * 1024 * 1024,
  });
  if (!result.stdout) {
    throw new Error(`npm ls lieferte keine Ausgabe: ${result.stderr}`);
  }
  const names = new Set();
  (function collect(dependencies) {
    for (const [name, info] of Object.entries(dependencies ?? {})) {
      if (info.version) names.add(name);
      collect(info.dependencies);
    }
  })(JSON.parse(result.stdout).dependencies);
  return names;
}

const root = process.cwd();
const packages = new Map();
for (const [id, license] of installedPackages(path.join(root, "node_modules"))) {
  packages.set(id, license);
}
if (!includeDev) {
  const production = productionPackages();
  for (const id of [...packages.keys()]) {
    const name = id.slice(0, id.lastIndexOf("@"));
    if (!production.has(name)) packages.delete(id);
  }
}

const violations = [...packages].filter(
  ([, license]) => FORBIDDEN.test(license) || license === "UNBEKANNT",
);

for (const [pkg, license] of [...packages].sort()) {
  const flag = violations.some(([v]) => v === pkg) ? "  <-- PRÜFEN" : "";
  console.log(`${pkg.padEnd(48)} ${license}${flag}`);
}
console.log(`\n${packages.size} Pakete geprüft, ${violations.length} Auffälligkeiten.`);

if (violations.length > 0) {
  console.error("Lizenzprüfung fehlgeschlagen. Bitte Eintrag in docs/licenses.md klären.");
  process.exit(1);
}
