// Fails unless pi-subagents, run from here, would launch each of Development's
// lens agents exactly as Development defines it. A reviewing Session runs this
// in its worktree before the agent starts.
//
//   node check-lenses.mjs <agents dir>
//
// The lenses are the `*.md` files of <agents dir>. Exit 0 when every one passes;
// exit 1 with one line on stderr for each that does not.

import { existsSync, readdirSync, readFileSync, realpathSync } from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
// Not part of the package's interface: an upgrade that moves it fails the tests.
import {
  discoverAgents,
  discoverAgentsAll,
  findBlockingAgentDiagnostic,
} from "./node_modules/pi-subagents/src/agents/agents.js";

// Core keeps the last 2000 characters of a failed setup, which seven lines of
// this length fit in.
const LINE_CHARS = 250;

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

// The providers this project's settings hold agent overrides for. pi-subagents
// applies them at launch, for the provider of the Session's model, which is not
// known here.
function overriddenProviders(cwd) {
  const file = discoverAgentsAll(cwd).projectSettingsPath;
  if (!file || !existsSync(file)) return [];
  const settings = JSON.parse(readFileSync(file, "utf8"));
  return Object.keys(settings.subagents?.agentOverridesByProvider ?? {});
}

// Why the lens fails, or undefined when it passes. `here` is discovery from the
// worktree; `clean` is discovery from `/`, which has no project to change it.
function failure(name, file, here, clean) {
  const find = (discovered) => discovered.agents.find((agent) => agent.name === name);
  const agent = find(here);
  const blocking = findBlockingAgentDiagnostic(name, agent, here.agentDiagnostics);
  if (!agent) return blocking ? `not found: ${blocking.error}` : "not found";
  if (realpathSync(agent.filePath) !== realpathSync(file)) {
    return `is not Development's definition: ${agent.filePath}`;
  }
  if (!isDeepStrictEqual(agent, find(clean))) return "changed by this project's settings";
  if (blocking) return `blocked by ${blocking.filePath}: ${blocking.error}`;
  return undefined;
}

const dir = path.resolve(process.argv[2]);
const lenses = lensNames(dir);
if (lenses.length === 0) fail(`no lens definitions in ${dir}`);

try {
  const cwd = process.cwd();
  const discoveries = [undefined, ...overriddenProviders(cwd)].map((provider) => ({
    provider,
    here: discoverAgents(cwd, "both", provider),
    clean: discoverAgents("/", "both", provider),
  }));
  for (const name of lenses) {
    const file = path.join(dir, `${name}.md`);
    for (const { provider, here, clean } of discoveries) {
      const reason = failure(name, file, here, clean);
      if (!reason) continue;
      fail(`lens ${name}: ${provider ? `with provider ${provider}, ` : ""}${reason}`);
      break;
    }
  }
} catch (error) {
  for (const name of lenses) fail(`lens ${name}: discovery failed: ${error.message}`);
}
