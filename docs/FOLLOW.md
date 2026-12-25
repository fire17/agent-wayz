# One conversation, one live map

Give a coding agent the repository URL with the whole job, even midway through a chat. Ask it to use the tool. An agent that reads the README or AGENTS.md can attach from the original project with just the executable in the checkout.

    ~/agent-wayz/bin/waze follow

The first line is the map ID. The next is a local address. The page stays up in the background and selects a free port in 8390–8409. On macOS the browser opens automatically unless you pass --no-open. The **Conversation** button shows the running log. Select a highlighted phrase to see the associated waypoint. Drag the timeline to see the plan before a change.

## What is automatic

The first pass starts at byte zero. Each new request makes draft stops from headings and paragraphs or groups of phrases. Short tool labels and visible replies appear on the timeline with the active waypoint where available. The current agent names outcomes, links dependencies, reports milestones, checks tests and makes decisions about changed scope. Follow-up text creates new stops immediately. The agent can fold a correction into an existing task with the reroute command. Counting phrases establishes coverage only. Review the meaning of each stop.

The page checks once per second while the server runs. A runtime may delay flushing. A partial JSONL line waits for its newline. An exclusive lock, a committed batch of events, stable source keys and a saved cursor protect retries. Running the same command again resumes after a server restart. This assumes a single append-only file. Unexpected replacement, truncation, an invalid complete row or a changed boundary raises an error. Restore access to the original record before continuing. No other session is selected.

## Runtime and privacy boundaries

| Source | Required local record | What is used |
| --- | --- | --- |
| Claude Code | CLAUDE_CODE_SESSION_ID and one matching `projects/*/ID.jsonl` under CLAUDE_CONFIG_DIR or ~/.claude | Main-session user messages and assistant text and tool-use blocks with matching sessionId |
| Codex | CODEX_THREAD_ID and a matching rollout under CODEX_HOME/sessions/YYYY/MM/DD or ~/.codex/sessions/YYYY/MM/DD with the matching session_meta ID | event_msg user_message, visible assistant output_text and call records from response_item. A typed codex_app create_thread or send_message_to_thread delegation contributes only its input as a delegated task |
| Manual | No transcript required | The visible text supplied on stdin and progress reported by the agent |

Use --runtime to disambiguate two inherited IDs. Never choose a file by time, project name or content. These environment variables identify a trusted local agent. Someone who can change your environment or read your files already has the same local access. The tool does not recover missing history, read other chats, follow helpers into their own logs or decode images. A runtime that only saves model input copies, synthetic context or compacted summaries may have no usable user messages. The report flags an empty import. Compare it with the actual conversation.

Followed maps have a separate server and private folder under ~/.agentwaze/following/MAP (or AGENTWAZE_HOME/following/MAP). The folder includes a local binding and cursor. Reuse the map ID with the same environment for subsequent commands. A fresh manual session creates a new map. Ordinary boards remain separate. Use the [skill](../skills/agent-wayz/SKILL.md) for command examples.

Follow mode uses no external planner, other sessions, global history, agent launching or voice. It omits reasoning blocks, system and developer messages, raw tool inputs and ordinary results. It masks common credentials in visible text. Pattern matching can miss secrets or hide ordinary text. Keep confidential material out of tracked conversations and manual reports. Use manual mode with prefiltered text for sensitive jobs. The loopback page is for a trusted single-user machine. Other local processes can access it. Never forward the port, share the data folder or commit a transcript.

Use the pause command to stop reading. The page remains available. Re-run follow in the same session to resume. Local data persists after uninstalling links.

## Reproduce the integration check

From the checkout with Chrome and uvx available, run

    uvx --python 3.14 --with pytest python -m pytest -q tests
    uvx --python 3.14 --with playwright python tools/prove_follow.py

The second command uses separate temporary homes and generated Claude Code and Codex records. It installs the links, reserves the default port, imports earlier context and 1,500 ferry bookings, checks every displayed character in Chrome, appends activity and a new format requirement, updates the actual waypoint and verifies a JSON manifest. It also types a change on the page and checks recovery after a server restart. No model is queried. This checks the software and the recorded formats. To test agent judgment separately, give a fresh agent prior context, then the URL and a large job, then a correction. Inspect the named stops, actual work, timeline and coverage.
