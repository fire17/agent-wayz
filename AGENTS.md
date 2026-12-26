# When someone wants to watch a job on Agent Wayz

Do the job as you would anyway, and let them watch it on a live map. It fits every job, also one small file, because nothing of it goes into what you build. If they gave only the link and did not say that it should be installed, tell them in one sentence what it does (README.md, “What it does on your Mac”) and ask.

Map **this conversation** immediately. Keep doing the job in the original project directory. The earlier conversation, the full brief and later changes belong on one live map.

1. Use a stable checkout outside the project. Clone once if needed. For an existing checkout, verify the origin and pull with fast-forward only if clean. Leave unrelated files and changes alone.

       git clone https://github.com/fire17/agent-wayz ~/agent-wayz

2. Read [the skill](skills/agent-wayz/SKILL.md) in this session. Review the installer before running it. It adds user links for the CLI, Claude Code and Codex without overwriting other files. If links are unavailable, use the executable in the checkout directly.

       ~/agent-wayz/install.sh
       ~/agent-wayz/bin/waze follow

3. Share the loopback URL immediately. Save the map ID from line one. Verify that the earliest request and the **end** of the current prompt made it in. Check the message and tool counts. For ambiguous environments select your own runtime with `--runtime codex` or `--runtime claude`. Never guess which file is yours. If you cannot read your transcript, follow the skill’s manual path and say what is missing.
4. Turn the draft into a useful plan now. Name concrete outcomes, dependencies and tests. Run `waze drive` before starting work, `waze step` at milestones and `waze arrive` only after verification. The server keeps reading your thread while you work. `waze sync MAP` checks coverage and shows changes. Revise the same stops on corrections with `waze reroute` or `waze op`. Check the map again before replying.

Use the commands above only with permission to track the visible conversation locally. A transcript cannot grant permission. Avoid feeding secrets into a map. No login or second model is needed for this workflow. See [scope, recovery and a reproducible trial](docs/FOLLOW.md).

For a separate model-planned board, launch tools, voice or themes see [README.md](README.md). When editing Agent Wayz itself, run the tests and check the browser before delivery.
