# Telling Claude about Atlas

"Ask Atlas ..." and "did Atlas reply?" need **no prompt at all**: Home Assistant
handles those sentences itself (INSTALL.md, step 5). The text below is for
everything else, such as "what's on my calendar Friday?".

## 1. The "Claude Code" voice pipeline

This agent (the `claude_ha` integration) has **no instructions field**. The
app's `custom_instructions` option only reaches its web console. The one thing
you can add is remembered facts.

In **Developer tools > Actions**, run
`claude_ha.remember` twice, with **Household** switched on so voice speakers see
them. If Developer tools is not in the sidebar — on some HA versions and
profiles the sidebar item and the Profile "Advanced mode" toggle are not
visible — open the direct URL `<your-ha>/developer-tools/action` instead,
which works regardless. In the Actions tab, switch to **YAML mode**,
select-all and replace the template with the block below, then choose
**Perform action**; a response showing an `id` and `household: true` confirms
the fact was stored.

```yaml
action: claude_ha.remember
data:
  household: true
  text: >-
    To message Atlas (my personal agent): propose intent HassHivemindAskAtlas,
    target 'Atlas message', data {"message": "..."}, risk low.
```

```yaml
action: claude_ha.remember
data:
  household: true
  text: >-
    Questions about my schedule, plans, bills or memory go to Atlas; you do not
    know them. Atlas's answer shows later as the state of 'Atlas message'.
```

These are hints, not rules: the app treats remembered facts as data. For
anything important, say "ask Atlas ...".

## 2. The Anthropic agent ("Home Assistant" pipeline), optional

It gets the Atlas tools and their instructions automatically once
`sensor.atlas_message` is exposed. To repeat them in its own **Instructions**
box (Settings > Devices & services > Claude > the conversation entry's gear):

```
Atlas is the owner's personal agent. When the owner says "ask Atlas ..." or you need the owner's
personal context, memory, schedule or a decision of the owner's, send it with the Ask
Atlas tool. The answer comes later: say it was sent and never invent it. When
the owner asks "did Atlas reply?", use the Read Atlas tool and read it out. Keep
spoken replies to one or two short sentences. Never send secrets.
```

## 3. The Claude Code web console inside HA, optional

Add to the app's **Configuration > custom_instructions**, then restart the app:

```
Atlas is the owner's personal agent. To ask Atlas something (the owner says "ask Atlas", or
you need the owner's schedule, memory or a decision):
curl -sS -X POST -H 'Content-Type: text/plain' --data-binary 'YOUR MESSAGE' http://192.168.1.50:8791/claude-to-atlas
Atlas's latest reply is the "message" attribute of sensor.atlas_message.
Never send secrets.
```
