// Dead code in the given paths, for `platform/check deep`.
// Knip decides "unused" from the import graph of the whole project, so it runs
// on all of platform/ui and this script keeps only the findings under the paths.
// Findings never fail; exit 1 means knip could not run or printed no JSON.
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const uiDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

const KINDS = ["files", "dependencies", "devDependencies", "exports", "types", "unlisted", "unresolved"];

function under(file, given) {
  return file === given || file.startsWith(given.endsWith(path.sep) ? given : given + path.sep);
}

/** Findings of knip's JSON report whose file is one of `paths` or under one; paths are absolute or relative to `uiDir`. */
export function filterIssues(json, paths) {
  const report = JSON.parse(json);
  const given = paths.map((p) => path.resolve(uiDir, p));
  const kept = [];
  for (const issue of report.issues ?? []) {
    const file = path.resolve(uiDir, issue.file);
    if (!given.some((g) => under(file, g))) continue;
    for (const kind of KINDS) {
      for (const item of issue[kind] ?? []) kept.push({ file: issue.file, kind, name: item.name });
    }
  }
  return kept;
}

function main(paths) {
  const bin = path.join(uiDir, "node_modules", ".bin", "knip");
  const run = spawnSync(bin, ["--reporter", "json"], { cwd: uiDir, encoding: "utf8", maxBuffer: 1 << 28 });
  if (run.error) throw run.error;
  let kept;
  try {
    kept = filterIssues(run.stdout, paths);
  } catch (error) {
    console.error(`knip did not produce a JSON report (exit ${run.status}): ${error.message}`);
    console.error(run.stderr);
    process.exit(1);
  }
  for (const { file, kind, name } of kept) console.log(`${file}: ${kind} ${name}`);
  if (kept.length === 0) console.log("No dead code found in the given paths.");
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main(process.argv.slice(2));
