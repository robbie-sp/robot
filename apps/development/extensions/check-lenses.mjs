// Fails unless pi-subagents, run from here in an untrusted Session, would
// launch each of Development's lens agents as Development defines it, and the
// project can configure nothing that still reaches the review. A reviewing
// Session runs this in its worktree before the agent starts.
//
//   node check-lenses.mjs <agents dir>
//
// The lenses are the `*.md` files of <agents dir>. Exit 0 when every check
// passes; exit 1 with one line on stderr for each lens that does not, one for a
// watchdog and one for scheduled runs.

import { existsSync, readdirSync, realpathSync } from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
// Not part of the package's interface: an upgrade that moves one fails the tests.
import { getAgentRefinementPath } from "./node_modules/pi-subagents/src/agents/agent-refinements.js";
import {
  discoverAgents,
  findBlockingAgentDiagnostic,
} from "./node_modules/pi-subagents/src/agents/agents.js";
import { scheduledRunStorePath } from "./node_modules/pi-subagents/src/runs/background/scheduled-runs.js";
import { resolveWatchdogConfig } from "./node_modules/pi-subagents/src/watchdog/settings.js";

// Core keeps the last 2000 characters of a failed setup, which nine lines of
// this length fit in.
const LINE_CHARS = 220;

function fail(line) {
  console.error(line.replace(/\s*\n\s*/g, " ").slice(0, LINE_CHARS));
  process.exitCode = 1;
}

function lensNames(dir) {
  try {
    return readdirSync(dir)
      .filter((file) => file.endsWith(".md"))
      .map((file) => file.slice(0, -".md".length))
      .sort();
  } catch {
    return [];
  }
}

// Why the lens fails, or undefined when it passes. `discovered` is what
// pi-subagents finds from `cwd` with the project untrusted, which still takes
// the machine user's agents and settings. A refinement is read whatever the trust.
function lensFailure(name, file, discovered, cwd) {
  const agent = discovered.agents.find((candidate) => candidate.name === name);
  const blocking = findBlockingAgentDiagnostic(name, agent, discovered.agentDiagnostics);
  if (!agent) return blocking ? `not found: ${blocking.error}` : "not found";
  if (realpathSync(agent.filePath) !== realpathSync(file)) {
    return `is not Development's definition: ${agent.filePath}`;
  }
  if (blocking) return `blocked by ${blocking.filePath}: ${blocking.error}`;
  const refinement = getAgentRefinementPath(cwd, name);
  if (existsSync(refinement)) {
    return `the branch has a refinement: ${path.relative(cwd, refinement)}`;
  }
  return undefined;
}

// Why the watchdog, a second reviewer, fails the check, or undefined. Its
// project settings apply whatever the trust, and may be a parent directory's.
// Enabled, by anyone's settings, it reads the branch's WATCHDOG.md.
function watchdogFailure(cwd) {
  const here = resolveWatchdogConfig(cwd);
  // `/` has no project, so what differs from it is the project's doing.
  if (!isDeepStrictEqual(here.config, resolveWatchdogConfig("/").config)) {
    const { path: settings } = here.sources.find((source) => source.scope === "project");
    return `${path.relative(cwd, settings)} changes subagents.watchdog`;
  }
  const { enabled, main, guidance } = here.config;
  const guided = (enabled || main.enabled) && guidance.watchdogMd;
  if (guided && existsSync(path.join(cwd, ".pi", "WATCHDOG.md"))) {
    return "the watchdog is enabled and the branch has .pi/WATCHDOG.md";
  }
  return undefined;
}

// Why the branch's scheduled runs fail the check, or undefined. A Session starts
// a due one with the branch's own task, whatever the trust.
function schedulesFailure(cwd) {
  const store = scheduledRunStorePath(cwd);
  return existsSync(store) ? `the branch has ${path.relative(cwd, store)}` : undefined;
}

const dir = path.resolve(process.argv[2]);
const lenses = lensNames(dir);
if (lenses.length === 0) fail(`no lens definitions in ${dir}`);

try {
  const cwd = process.cwd();
  const discovered = discoverAgents(cwd, "both", undefined, { projectTrusted: false });
  for (const name of lenses) {
    const reason = lensFailure(name, path.join(dir, `${name}.md`), discovered, cwd);
    if (reason) fail(`lens ${name}: ${reason}`);
  }
  const watchdog = watchdogFailure(cwd);
  if (watchdog) fail(`watchdog: ${watchdog}`);
  const schedules = schedulesFailure(cwd);
  if (schedules) fail(`schedules: ${schedules}`);
} catch (error) {
  for (const name of lenses) fail(`lens ${name}: discovery failed: ${error.message}`);
}
