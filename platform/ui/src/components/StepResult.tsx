import { type StepOut, useRepository } from "../client";
import { Markdown } from "./Markdown";

type Result = NonNullable<StepOut["result"]>;

/** The result's `summary` when it is a non-blank string, else null. */
export function summaryOf(result: Result): string | null {
  const summary = result.summary;
  return typeof summary === "string" && summary.trim() !== "" ? summary : null;
}

/** The result as a fenced `json` block, its fence longer than any backtick run inside so the text cannot end it early. */
export function jsonFence(result: Result): string {
  const json = JSON.stringify(result, null, 2);
  const longest = Math.max(0, ...(json.match(/`+/g) ?? []).map((run) => run.length));
  const fence = "`".repeat(Math.max(3, longest + 1));
  return `${fence}json\n${json}\n${fence}`;
}

/** A Step's result: its summary as markdown, then the whole result as highlighted JSON. */
export function StepResult({ result }: { result: Result }) {
  const repository = useRepository();
  const summary = summaryOf(result);
  const full = (
    <div className="prose">
      <Markdown>{jsonFence(result)}</Markdown>
    </div>
  );
  return (
    <details>
      <summary>Result</summary>
      {summary === null ? (
        full
      ) : (
        <>
          <div className="prose">
            <Markdown repository={repository}>{summary}</Markdown>
          </div>
          <details>
            <summary>Full result</summary>
            {full}
          </details>
        </>
      )}
    </details>
  );
}
