#!/usr/bin/env node
// pi-bridge: runs one dev-agent turn through the pi SDK, then exits.
//
//   node pi-bridge.mjs < request.json
//
// request: {
//   "command": "info" | "turn" | "continue" | "loadout",
//   "sessionDir", "sessionFile" (null to start a new session), "cwd", "eventsFile", "timeoutMs",
//   "message"            (turn only),
//   "packageDir", "agentDir", "modelsFile",
//   "model": {"provider", "id", "thinkingLevel"},
//   "extensions": [absolute paths], "skills": [absolute paths],
//   "settings": {...}    (pi settings, in memory; nothing is read from settings files)
// }
//
// The factory runs this process inside bubblewrap, so pi's own tools need no confinement here.
// Session events are appended to `eventsFile` (JSON Lines). stdout carries exactly one JSON
// line: {"ok": true, ...} or {"ok": false, "error": "...", "interrupted": bool}.
//
// "continue" runs a turn without a new message, from a session that ends mid-turn (a tool
// result), e.g. one cut from another session's history. "loadout" (read-only) helps make and
// check such a session: see runLoadout.

import { appendFileSync, existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

// Extensions may log diagnostics, but stdout is reserved for the response.
console.log = console.info = console.debug = console.error;

let session;
let finished = false;
let eventsFile;

function finish(result) {
  if (finished) return;
  finished = true;
  process.stdout.write(JSON.stringify(result) + "\n", () => process.exit(result.ok ? 0 : 1));
}

async function stop(error, interrupted = false) {
  // Abort cooperatively so pi persists the interrupted response, but bound cleanup.
  logEvent({ type: "bridge_error", error, interrupted });
  const forcedExit = setTimeout(() => finish({ ok: false, error, interrupted }), 5000);
  try {
    session?.abortCompaction();
    await session?.abort();
    session?.dispose();
  } catch {
    // already failing
  } finally {
    clearTimeout(forcedExit);
    finish({ ok: false, error, interrupted });
  }
}

function logEvent(record) {
  if (!eventsFile) return;
  appendFileSync(eventsFile, JSON.stringify({ t: new Date().toISOString(), ...record }) + "\n");
}

async function openSession(req) {
  const sdk = await import(pathToFileURL(join(req.packageDir, "dist/index.js")).href);
  const cwd = resolve(req.cwd);
  const sessionFile = req.sessionFile ? resolve(req.sessionFile) : null;
  for (const p of [cwd, req.modelsFile, ...req.extensions, ...req.skills]) {
    if (!existsSync(p)) throw new Error(`not found: ${p}`);
  }
  const extensionFactories = [];
  const additionalExtensionPaths = [...req.extensions];
  if (req.model.provider === "llama.cpp") {
    // SDK sessions don't install CLI built-ins: reuse pi's own llama.cpp provider.
    const { default: factory } = await import(
      pathToFileURL(join(req.packageDir, "dist/extensions/llama/index.js")).href
    );
    extensionFactories.push({ name: "llama.cpp", factory, builtin: true });
    additionalExtensionPaths.unshift("builtin:llama.cpp");
  }
  const settingsManager = sdk.SettingsManager.inMemory(req.settings);
  const modelRuntime = await sdk.ModelRuntime.create({
    authPath: join(req.agentDir, "auth.json"),
    modelsPath: req.modelsFile,
    modelsStorePath: join(req.agentDir, "models-store.json"),
  });
  const services = await sdk.createAgentSessionServices({
    cwd,
    agentDir: req.agentDir,
    settingsManager,
    modelRuntime,
    resourceLoaderOptions: {
      noExtensions: true,
      additionalExtensionPaths,
      extensionFactories,
      noSkills: true,
      additionalSkillPaths: req.skills,
      noPromptTemplates: true,
      noThemes: true,
      // Only the project's own AGENTS.md: no global or ancestor context files.
      agentsFilesOverride: (base) => ({
        agentsFiles: base.agentsFiles.filter((f) => dirname(resolve(f.path)) === cwd),
      }),
    },
  });
  const loadErrors = services.resourceLoader.getExtensions().errors;
  if (loadErrors.length) throw new Error(`extension load failed: ${JSON.stringify(loadErrors)}`);
  const errors = services.diagnostics.filter((d) => d.type === "error");
  if (errors.length) throw new Error(`pi startup failed: ${JSON.stringify(errors)}`);
  const settingsErrors = settingsManager.drainErrors();
  if (settingsErrors.length) throw new Error(`settings failed: ${settingsErrors.map((e) => e.error).join("; ")}`);
  const model = services.modelRuntime.getModel(req.model.provider, req.model.id);
  if (!model) throw new Error(`model unavailable: ${req.model.provider}/${req.model.id}`);
  if (sessionFile && !existsSync(sessionFile)) throw new Error(`session file not found: ${sessionFile}`);
  const sessionManager = sessionFile
    ? sdk.SessionManager.open(sessionFile, req.sessionDir, cwd)
    : sdk.SessionManager.create(cwd, req.sessionDir);
  const created = await sdk.createAgentSessionFromServices({
    services,
    model,
    thinkingLevel: req.model.thinkingLevel,
    sessionManager,
  });
  session = created.session;
  const extensionErrors = [];
  await session.bindExtensions({ mode: "print", onError: (e) => extensionErrors.push(String(e.error)) });
  return { model, extensionErrors };
}

function describe(model) {
  return {
    sessionFile: session.sessionFile,
    model: { provider: model.provider, id: model.id, contextWindow: model.contextWindow, maxTokens: model.maxTokens },
    thinkingLevel: session.thinkingLevel,
    activeTools: session.getActiveToolNames(),
    contextUsage: session.getContextUsage() ?? null,
  };
}

// Keep everything except bulky image data.
function messageRecord(m) {
  const content = Array.isArray(m.content)
    ? m.content.map((c) => (c.type === "image" ? { type: "image", mimeType: c.mimeType } : c))
    : m.content;
  return { ...m, content };
}

function assistantText(m) {
  if (typeof m.content === "string") return m.content;
  return (m.content ?? []).filter((c) => c.type === "text").map((c) => c.text).join("\n").trim();
}

function subscribeLogging(state) {
  session.subscribe((event) => {
    switch (event.type) {
      case "message_end": {
        const m = event.message;
        logEvent({ type: "message_end", message: messageRecord(m) });
        if (m.role === "assistant") {
          const text = assistantText(m);
          if (text) state.lastText = text;
          if (["error", "aborted"].includes(m.stopReason)) {
            state.assistantErrors.push(m.errorMessage || `request ${m.stopReason}`);
          }
        }
        break;
      }
      case "tool_execution_start":
        state.toolCalls += 1;
        state.toolStart.set(event.toolCallId, Date.now());
        logEvent({ type: event.type, toolCallId: event.toolCallId, toolName: event.toolName, args: event.args,
          parentToolCallId: event.parentToolCallId });
        break;
      case "tool_execution_end": {
        const started = state.toolStart.get(event.toolCallId);
        logEvent({ type: event.type, toolCallId: event.toolCallId, toolName: event.toolName, isError: event.isError,
          durationMs: started ? Date.now() - started : null, result: event.result,
          parentToolCallId: event.parentToolCallId });
        break;
      }
      case "compaction_start":
        state.compactionStart = Date.now();
        logEvent({ type: event.type, reason: event.reason, contextUsage: session.getContextUsage() ?? null });
        break;
      case "compaction_end": {
        const r = event.result;
        const record = {
          type: event.type, reason: event.reason, aborted: event.aborted, willRetry: event.willRetry,
          errorMessage: event.errorMessage ?? null,
          durationMs: state.compactionStart ? Date.now() - state.compactionStart : null,
          tokensBefore: r?.tokensBefore ?? null, estimatedTokensAfter: r?.estimatedTokensAfter ?? null,
          summaryChars: r?.summary?.length ?? null, firstKeptEntryId: r?.firstKeptEntryId ?? null,
          contextUsageAfter: session.getContextUsage() ?? null,
        };
        state.compactions.push(record);
        logEvent(record);
        break;
      }
      case "agent_settled":
        state.settled = true;
        logEvent({ type: event.type, aborted: event.aborted });
        state.onSettled?.();
        break;
      case "auto_retry_end":
        // A transient error that pi retried successfully is not a failed turn.
        if (event.success) state.assistantErrors.pop();
        logEvent(event);
        break;
      case "auto_retry_start":
      case "summarization_retry_scheduled":
      case "summarization_retry_finished":
        logEvent(event);
        break;
      case "agent_end":
        logEvent({ type: event.type, willRetry: event.willRetry });
        break;
      default:
        break;
    }
  });
}

async function waitSettled(state, ms) {
  if (state.settled) return;
  await new Promise((resolveWait) => {
    const timer = setTimeout(resolveWait, ms);
    state.onSettled = () => {
      clearTimeout(timer);
      resolveWait();
    };
  });
}

async function runInfo(req) {
  const { model, extensionErrors } = await openSession(req);
  return { ...describe(model), systemPrompt: session.systemPrompt, extensionErrors };
}

async function runTurn(req) {
  const { model, extensionErrors } = await openSession(req);
  const state = {
    assistantErrors: [], compactions: [], toolStart: new Map(), toolCalls: 0, lastText: "",
    settled: false, onSettled: undefined,
  };
  subscribeLogging(state);
  logEvent({ type: "turn_start", message: req.message, sessionFile: session.sessionFile });
  await session.prompt(req.message, { expandPromptTemplates: false });
  await session.waitForIdle();
  // Post-turn automatic compaction can still be running after the run ends.
  await waitSettled(state, 120_000);
  await session.waitForIdle();
  const info = describe(model);
  logEvent({ type: "turn_end", contextUsage: info.contextUsage });
  return {
    sessionFile: session.sessionFile, contextUsage: info.contextUsage, model: info.model,
    reply: state.lastText, toolCalls: state.toolCalls, compactions: state.compactions,
    assistantErrors: state.assistantErrors, extensionErrors,
  };
}

// pi has no public API to continue from the session's leaf, so this mirrors its own run
// start (AgentSession._startRun) with agent.continue() in place of agent.prompt(): there is
// no starting message and no before_agent_start, as for any request in the middle of a turn.
// What pi does between two requests of a turn (threshold compaction, a prompt/tool loadout
// patch) runs inside the run, at the loop's first steering poll, where it would have run after
// the last tool result. Compaction then happens during an active run, as it did in the
// original session, so extensions that steer after it (TC's reorientation) are delivered
// before the first request.
async function continueFromLeaf() {
  const agent = session.agent;
  const leaf = agent.state.messages.at(-1);
  if (!leaf || leaf.role === "assistant") throw new Error(`cannot continue from ${leaf?.role ?? "an empty session"}`);
  const createLoopConfig = agent.createLoopConfig;
  agent.createLoopConfig = function (options) {
    agent.createLoopConfig = createLoopConfig;
    const config = createLoopConfig.call(this, options);
    const poll = config.getSteeringMessages;
    let first = true;
    config.getSteeringMessages = async () => {
      if (!first) return poll();
      first = false;
      const prepared = await agent.prepareNextTurnWithContext?.({ context: agent.createContextSnapshot() }, agent.signal);
      const messages = prepared?.messages ?? [];
      logEvent({ type: "continue_prepared", messages: messages.map(messageRecord) });
      return [...messages, ...(await poll())];
    };
    return config;
  };
  const prompt = agent.prompt;
  agent.prompt = async () => {
    agent.prompt = prompt;
    await agent.continue();
  };
  const prepareRun = session._prepareRun;
  session._prepareRun = async () => {
    session._prepareRun = prepareRun;
    return [];
  };
  await session._startRun({ messageType: "continue" });
}

async function runContinue(req) {
  const { model, extensionErrors } = await openSession(req);
  const state = {
    assistantErrors: [], compactions: [], toolStart: new Map(), toolCalls: 0, lastText: "",
    settled: false, onSettled: undefined,
  };
  subscribeLogging(state);
  logEvent({ type: "turn_start", continue: true, sessionFile: session.sessionFile });
  await continueFromLeaf();
  await session.waitForIdle();
  await waitSettled(state, 120_000);
  await session.waitForIdle();
  const info = describe(model);
  logEvent({ type: "turn_end", contextUsage: info.contextUsage });
  return {
    sessionFile: session.sessionFile, contextUsage: info.contextUsage, model: info.model,
    reply: state.lastText, toolCalls: state.toolCalls, compactions: state.compactions,
    assistantErrors: state.assistantErrors, extensionErrors,
  };
}

// For a session cut from another one, whose history was recorded with another configuration
// (e.g. another compaction extension): pi keeps the system prompt and tool declarations in
// the transcript as system messages, and appends a patch when they change.
// - without a sessionFile, `systemMessage`: what pi records at the start of a new session
//   with this configuration, to put in place of the cut session's first one;
// - with one, `systemMessage`: the patch pi would append to it before its next request (null
//   when the prompt and tools match), and `compactsFirst`: whether that request would
//   compact first.
// Use a scratch sessionDir: pi may create a session file there.
async function runLoadout(req) {
  const ai = await import(pathToFileURL(join(req.packageDir, "node_modules/@earendil-works/pi-ai/dist/index.js")).href);
  const { model } = await openSession(req);
  const options = { ...session._baseSystemPromptOptions, selectedTools: session.getActiveToolNames() };
  const systemMessage = (messages) => {
    const prompt = session._preparePromptAndToolLoadout({ ...options }, messages);
    const tools = ai.getToolStateChanges(ai.getCurrentTools(messages), session.agent.state.tools.map(ai.toToolDeclaration));
    if (!prompt && !tools.toolsAdded.length && !tools.toolsRemoved.length) return null;
    return {
      ...(prompt ?? { role: "system", content: "", timestamp: Date.now() }),
      ...(tools.toolsAdded.length ? { toolsAdded: tools.toolsAdded } : {}),
      ...(tools.toolsRemoved.length ? { toolsRemoved: tools.toolsRemoved } : {}),
    };
  };
  if (!req.sessionFile) return { ...describe(model), systemMessage: systemMessage([]) };
  return {
    ...describe(model),
    systemMessage: systemMessage(session.agent.state.messages),
    compactsFirst: session._exceedsCompactionThreshold(model, session.sessionManager.buildSessionProjection()),
    lastRole: session.agent.state.messages.at(-1)?.role ?? null,
  };
}

async function main() {
  const req = JSON.parse(readFileSync(0, "utf8"));
  eventsFile = req.eventsFile;
  for (const sig of ["SIGTERM", "SIGINT", "SIGHUP"]) process.on(sig, () => stop(`interrupted (${sig})`, true));
  const handlers = { info: runInfo, turn: runTurn, continue: runContinue, loadout: runLoadout };
  const handler = handlers[req.command];
  if (!handler) throw new Error(`unknown command: ${req.command}`);
  const timer = setTimeout(() => stop(`timeout after ${req.timeoutMs} ms`), req.timeoutMs);
  const result = await handler(req);
  clearTimeout(timer);
  session?.dispose();
  finish({ ok: true, ...result });
}

main().catch((e) => stop(String(e?.stack ?? e)));
