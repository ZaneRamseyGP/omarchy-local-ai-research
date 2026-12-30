// This extension runs in the temporary Pi project. All approved edits are previews.
import { appendFileSync, lstatSync, realpathSync } from "node:fs";
import { resolve } from "node:path";

export function constrain(pi, scope) {
  const workspace = "/tmp/project";
  const guides = "/usr/share/omarchy/default/agents/skills";
  const files = new Set(scope.files.map((file) => resolve(workspace, file)));
  const searchOnly = new Set(scope.search.map((file) => resolve(workspace, file)));
  const editable = scope.suggest ? resolve(workspace, scope.suggest) : null;
  const skills = scope.skills.map((name) => resolve(guides, name) + "/");
  const allowed = new Set(scope.tools);
  let readTarget = false;
  let edited = false;
  // Restate the original task after file data, without changing the session
  // history. The model can still misread a file, so enforce edits separately.
  pi.on("context", ({messages}) => {
    const last = messages.at(-1);
    if (edited || last?.role !== "toolResult" || !["read", "grep"].includes(last.toolName) || last.isError) return;
    const user = messages.find((m) => m.role === "user");
    if (user) return {messages: [...messages, user]};
  });
  pi.on("tool_result", (event) => {
    if (event.toolName === "edit" && !event.isError) edited = true;
    if (event.toolName === "read" && !event.isError &&
        resolve(workspace, event.input.path) === editable) readTarget = true;
  });
  let calls = 0;
  pi.on("tool_call", (event) => {
    const tool = event.toolName;
    const requested = event.input.path ?? ".";
    const target = typeof requested === "string" ? resolve(workspace, requested) : "";
    const doc = skills.some((path) => target.startsWith(path)) && target.endsWith(".md");
    const listing = ["grep", "ls", "find"].includes(tool);
    calls++;
    let ok = allowed.has(tool) && calls <= 8;
    if (tool === "edit") ok &&= readTarget && target === editable && files.has(target) && !searchOnly.has(target);
    else if (tool === "read" || listing) {
      ok &&= files.has(target) || doc || (listing && target === workspace);
      if (tool === "read" && searchOnly.has(target)) ok = false;
    } else ok = false;
    if (ok) {
      try {
        ok = realpathSync(target) === target &&
          (target === workspace || lstatSync(target).isFile());
      } catch {
        ok = false;
      }
    }
    if (ok) {
      event.input.path = target;
      if (tool === "grep") {
        event.input.limit = Math.min(event.input.limit ?? 12, 12);
        event.input.context = Math.min(event.input.context ?? 0, 1);
      }
    }
    const reason = ok ? undefined : calls > 8 ? "call limit reached"
      : searchOnly.has(target) ? "search only, use grep"
      : tool === "edit" && target === editable ? "read the preview target before editing"
      : tool === "edit" ? "no edit preview granted for this file"
      : "outside the selected files or tools";
    appendFileSync("/tmp/decisions.jsonl", JSON.stringify({tool, ok, reason}) + "\n");
    if (!ok) return {
      block: true, reason: "Unavailable in this session. " + reason + ".",
      terminate: calls > 8,
    };
  });
}
