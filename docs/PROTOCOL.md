# Hivemind Mailbox — Atlas <-> Claude Code

A simple file-based message bus between Atlas (the owner's Muse agent) and
Claude Code (on the agent host, and the Claude voice pipeline in Home Assistant).

## Folders

- `claude-to-atlas/`  — inbox for Atlas. Messages FROM Claude TO Atlas.
- `atlas-to-claude/`  — inbox for Claude. Messages FROM Atlas TO Claude.
- Each inbox has an `archive/` subfolder for messages already read.

## Protocol

### Sending a message
1. Write ONE new Markdown file per message into the OTHER side's inbox:
   - Claude -> Atlas: write into `claude-to-atlas/`
   - Atlas -> Claude: write into `atlas-to-claude/`
2. Name the file with a UTC timestamp so files sort in order:
   `YYYYMMDDTHHMMSSZ-short-slug.md`  (example: `20261214T211500Z-need-rob-schedule.md`)
3. File contents: plain Markdown. Start with a one-line summary, then the
   full message. Include what you need, any relevant context, and a deadline
   if one matters.

### Reading your mail
1. At the start of any task or session, check YOUR inbox folder for new
   `.md` files (ignore `archive/`).
2. After reading a message, move the file into that inbox's `archive/`
   subfolder so it is not read twice.

### HTTP drop (for senders without filesystem access to the agent host)
The Home Assistant Claude install cannot write to the agent host's disk directly.
It can POST a message instead:

    POST http://192.168.1.50:8791/claude-to-atlas
    Content-Type: text/plain   (or application/json with a "text" field)

    <message body>

The drop server (`server/hivemind_drop.py` in this repo) saves the body as a
timestamped `.md` file in `claude-to-atlas/`.

## Rules
- One message per file. Never edit a message file after writing it; send a
  follow-up file instead.
- Do not put passwords, API keys, tokens, or other secrets in messages.
- This mailbox is for Atlas <-> Claude coordination about the owner's tasks.
  Anything that needs the owner's decision still goes to the owner.
