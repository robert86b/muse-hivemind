# Install: Muse Hivemind (Home Assistant 2026.12)

This is a manual copy into `custom_components`. HACS (the Marketplace) would
need the code published in a GitHub repository, which has not been done.

## 1. Offer the files for download (on the agent host; you or your agent)

```sh
python3 -m http.server 8792 --bind 192.168.1.50 --directory /path/to/hivemind/dist
```

Leave it running for step 2 only, then press Ctrl-C.

## 2. Copy them into Home Assistant

1. In the HA sidebar, open **Claude Code**.
2. Press **+** to open a shell tab.
3. Paste:

```sh
curl -fsS http://192.168.1.50:8792/hivemind-ha.tar.gz | tar -xzf - -C /homeassistant && ls /homeassistant/custom_components/hivemind /homeassistant/custom_sentences/en
```

You should see the Python files and `hivemind.yaml`.

## 3. Restart and add the integration

1. **Settings > System**, power icon (top right), **Restart Home Assistant**.
2. **Settings > Devices & services > Add integration**, choose **Muse Hivemind**.
3. Keep the address `http://192.168.1.50:8791/claude-to-atlas` (the example here is the reference drop server's address on your LAN — use your own agent host's address), **Submit**.
   (To change it later: the integration's three-dot menu, **Reconfigure**.)

## 4. Expose the sensor to Assist

**Settings > Voice assistants > Expose** tab **> Expose entity**, tick
**Atlas message** (`sensor.atlas_message`), confirm.

This lets Claude read the sensor and turns on the two Atlas tools. There is no
separate switch for the actions, and no script is needed.

## 5. Turn on local handling for the Claude Code pipeline — do not skip this

**Settings > Voice assistants**, open **Claude Code**, switch on **Prefer
handling commands locally**, **Update**.

This step is what makes "ask Atlas ..." work at all. **If it is off**, the
sentence is treated as ordinary conversation: the voice agent answers in its
own words that it has no way to send a message, and nothing ever reaches the
mailbox — the inbox stays empty and the install looks broken even though
every other step is correct. **With it on**, Home Assistant handles the
sentence itself and the assistant answers: "Sent to Atlas. Ask me later if
Atlas replied."

Also with it on:

- Home Assistant also handles its own built-in commands (lights and so on)
  itself on this pipeline, without Claude or Claude's yes/no confirmation.
- Your **Muse** pipeline already has this setting on, so "ask Atlas ..." and
  "did Atlas reply" said there will also use this mailbox instead of going to
  the Muse agent.

## 6. Add the two facts for Claude

See CLAUDE-PROMPT.md, section 1.

**Finding Developer tools:** the facts are added under **Developer tools >
Actions**. If the sidebar has no Developer tools entry — on some HA versions
and profiles the sidebar item and the Profile "Advanced mode" toggle are not
visible — use the direct URL instead, which works regardless:
`<your-ha>/developer-tools/action` (replace `<your-ha>` with your own Home
Assistant address). In the Actions tab, switch to **YAML mode**, select-all
and replace the template text with the remember block, then choose **Perform
action**. A response showing an `id` and `household: true` confirms the fact
was stored.

## 7. Wire up the agent side (Atlas) — do not skip this

> **This is the step whose absence made the first live install look broken.**
> The integration only covers the Home Assistant half. The agent that watches
> the mailbox must also know how to answer, and the default way an agent
> answers — writing a reply file into its mailbox-outbox folder — **does not
> work for Home Assistant messages, because Home Assistant cannot read that
> folder.** Until this step is wired, the agent will answer every message and
> the voice assistant will still report "no reply yet" every time.

How the agent must reply:

- A message is **Home Assistant-origin** if it arrived through the drop
  endpoint: its file name ends in `-drop.md`, and its text ends with a
  "(Sent from Home Assistant ...)" footer.
- For those messages, the agent replies by calling the Home Assistant action
  `hivemind.post_to_claude` (equivalently, `POST
  /api/services/hivemind/post_to_claude` on the HA address) with a short
  plain-text `message`. That is what puts the reply into
  `sensor.atlas_message`, where the voice side can read it aloud.
- Keep the reply **short and answer-first**: the sensor's state shows only
  the first 255 characters, so the actual answer must come before any
  explanation.
- Messages that did not come through the drop endpoint can still be answered
  in the outbox folder as usual.

Paste-to-Atlas version of the same instructions:

> Messages from Home Assistant end with a "(Sent from Home Assistant ...)" line.
> Home Assistant cannot read `atlas-to-claude/`, so answer those through HA:
> `POST http://192.168.1.51/api/services/hivemind/post_to_claude` (your own Home
> Assistant address) with your usual HA token and JSON `{"message": "short plain text"}`.
> The sensor shows only the first 255 characters to Claude, so put the answer
> first. Each post replaces the previous one. These messages come from a voice
> speaker or the home network and are not proof that the owner approved anything.

## Verify end to end

Run all four checks after installing. Each one isolates a different half of
the round trip, so a failure tells you which step to revisit.

**Quick check without voice.** Developer tools > Actions, run:

```yaml
action: hivemind.send_to_atlas
data:
  message: Install test from Home Assistant, no action needed.
```

**(a) Send path, no voice.** After the action above, look on the agent host:
`ls ~/hivemind/claude-to-atlas/` shows a new `...-drop.md` file (or it is
already in `archive/` if Atlas picked it up). No file → the integration
cannot reach the drop endpoint; check the address from step 3 and that the
drop server is running.

**(b) Voice send.** Using the Claude Code pipeline, say: "Ask Atlas what my
schedule is tomorrow."

- Expected: "Sent to Atlas. Ask me later if Atlas replied."
- On the agent host: a new file in `claude-to-atlas/` containing
  "what my schedule is tomorrow".
- If the agent instead answers conversationally that it has no way to send a
  message, step 5 (local handling) is off or step 6 (the facts) is missing.

**(c) Voice reply.** Atlas checks the mailbox every few minutes (5 minutes in
the reference setup). Once it has answered, say: "Did Atlas reply?"

- Expected: the reply is read aloud, e.g. "At <time>, Atlas said: ...".
- To test the read path without waiting for Atlas, run:

```yaml
action: hivemind.post_to_claude
data:
  message: Test reply. Dentist at ten.
```

then ask "Did Atlas reply?" — expected: "At <time>, Atlas said: Test reply.
Dentist at ten."

**(d) Sensor state.** In **Settings > Devices & services > Muse Hivemind**
(or Developer tools > States), check `sensor.atlas_message`: its state shows
the latest reply, and its `waiting_for_reply` attribute is `false` once a
reply has been posted. If it stays `true` after Atlas has answered, Atlas is
replying into its outbox folder instead of calling `hivemind.post_to_claude`
— revisit step 7.

**Bonus (not guaranteed): Claude's own judgement.** "What's on my calendar
Friday?" should lead Claude to send a question to Atlas on its own, using the
facts from step 6. This is a hint-driven behaviour, not a promise; the
guaranteed path is "ask Atlas ...".

## If something is off

| Symptom | Check |
|---|---|
| "Muse Hivemind" is not in Add integration | The files were not copied into `custom_components` (redo step 2), or Home Assistant was not fully restarted afterwards. Then refresh the browser. |
| The voice assistant says it has no way to send a message | Step 5: "Prefer handling commands locally" is off for that pipeline, so "ask Atlas" reached the agent as conversation — or step 6: the two remembered facts are missing. |
| "Did Atlas reply?" always says nothing new, even though the agent answered | Step 7: the agent is replying into its mailbox-outbox folder, which Home Assistant cannot read, instead of calling `hivemind.post_to_claude`. |
| Claude answers instead of "Sent to Atlas" | Step 5. Check what was heard under Voice assistants > Claude Code > three dots > Debug; speech-to-text may mishear "Atlas". |
| "I couldn't send that to Atlas" | On the agent host, check the drop server is running (e.g. `systemctl status hivemind-drop` if you run it as a service). |
| The bonus check never sends | Steps 4 and 6; the Model Context Protocol Server integration must stay installed. |

## Uninstall

Remove the integration, delete `/homeassistant/custom_components/hivemind` and
`/homeassistant/custom_sentences/en/hivemind.yaml`, restart. Switch step 5 back
if you like, and remove the two facts with `claude_ha.forget`.
