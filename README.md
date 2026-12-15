# Muse Hivemind

A two-way message link between a Home Assistant voice assistant and your
Muse agent — so the voice assistant in your house can ask your personal
agent questions, and read its answers back to you out loud.

It was built for the **Claude Code** voice pipeline in Home Assistant (the
`claude_ha` integration), where a personal agent — in the reference setup,
an agent named **Atlas** running on Muse — lives outside Home Assistant
and knows the things a voice assistant doesn't: your memory, schedule,
messages, and the decisions that are yours to make.

## How it works

**Voice → agent.** Say *"Ask Atlas what my schedule is tomorrow."* Home
Assistant matches the sentence itself (custom sentences, handled locally),
and the integration POSTs the message to a tiny drop endpoint on the agent
host. The agent polls that inbox, does the work, and answers.

**Agent → voice.** The agent replies by calling the Home Assistant action
`hivemind.post_to_claude` over the HA REST API. The reply lands in
`sensor.atlas_message`. Say *"Did Atlas reply?"* and the voice assistant
reads the latest reply aloud. Only the latest reply is kept, and an old
reply is never passed off as a new one.

Two building blocks:

- **`custom_components/hivemind/`** — the Home Assistant integration: the
  `send_to_atlas` / `post_to_claude` actions, the `sensor.atlas_message`
  sensor, the two voice intents, and the same intents offered as LLM tools
  (for Assist agents and the MCP server) while the sensor is exposed.
- **`server/hivemind_drop.py`** — the agent-side reference drop server:
  a stdlib-only Python HTTP endpoint that saves each posted message as a
  Markdown file in an inbox folder. The mailbox protocol it implements is
  described in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Requirements

- Home Assistant **2026.12** (developed and tested against 2026.12.2).
- The pipeline you use it with must have **"Prefer handling commands
  locally"** switched on. The "ask Atlas" sentences are handled by Home
  Assistant itself, not by the conversation agent — the Claude Code agent
  can only *propose* intents, and its judgement about when to ask is a
  hint, not a guarantee. For anything important, say "ask Atlas …".
  Note that with local handling on, Home Assistant also runs its own
  built-in commands (lights and so on) on that pipeline itself.
- A reachable drop endpoint on your LAN (the reference server, or anything
  that accepts the same POST). The endpoint address is the integration's
  only setting, entered in its setup screen — no secrets in code.

## Install

Full steps are in [docs/INSTALL.md](docs/INSTALL.md). In short:

1. Run the drop server on the agent host (see `server/hivemind_drop.py`;
   bind address, port, and inbox folder are environment variables).
2. Copy `custom_components/hivemind/` and `custom_sentences/en/hivemind.yaml`
   into your Home Assistant config, then restart Home Assistant.
3. Add the **Muse Hivemind** integration and enter your drop endpoint's
   address (for example `http://192.168.1.50:8791/claude-to-atlas`).
4. Expose **Atlas message** (`sensor.atlas_message`) to Assist — this also
   turns on the LLM tools.
5. Turn on **Prefer handling commands locally** for the pipeline.
6. Optionally teach the voice agent the two remembered facts in
   [docs/CLAUDE-PROMPT.md](docs/CLAUDE-PROMPT.md) so it offers to ask your
   agent about schedule and memory questions on its own.

## Security — read this first

**The drop endpoint has no authentication.** Anyone who can reach it —
anyone on your LAN, or anyone who can talk to a voice speaker in your
house — can leave a message for your agent. Therefore:

- Keep the endpoint on a **trusted LAN only**. Never port-forward it or
  expose it to the internet.
- A message that arrives through the endpoint is **not proof of the
  owner's approval** for anything. Agents should treat these messages as
  requests and information, never as authorization — anything that needs
  the owner's decision still goes to the owner.
- Never send secrets (passwords, tokens, keys) through the mailbox.

## Tests

`tests/run_ha_test.py` runs an end-to-end check against a throwaway Home
Assistant (nothing live is touched): the setup flow, both actions, the
voice sentences reaching the mailbox, replies being read back, the tools
appearing only while the sensor is exposed, and the mailbox-down case.

## License

MIT — see [LICENSE](LICENSE).
