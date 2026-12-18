# Offline session tool

Python 3.9+, standard library only. Files and command output use UTF-8, including redirected Windows output. The tool packages work for the current chat or another authorized model. It does not itself call an LLM, read chat history, browse, register an agent or choose a model. No API credentials are needed.

Use an explicit task-owned session path. Session files contain prompt/context/answers in plain text; include only relevant information and do not share them without authority. Files are bounded at 128 KiB each. New session paths must not exist. State updates use atomic replacement; concurrent writers to one session are unsupported.

```powershell
$wb = '${USER_HOME}\.codex\skills\prompt-workbench\scripts\workbench.py'
python $wb start --prompt-file .\rough.txt --mode chat --session .\session.json
python $wb packet --session .\session.json
# Give the emitted packet to the active chat. Save its JSON result as result.json.
python $wb accept --session .\session.json --result .\result.json
# If clarification is requested, show the question to the user, save their answer:
python $wb answer --session .\session.json --answer-file .\answer.txt
python $wb packet --session .\session.json
# After a ready result has been accepted:
python $wb render --session .\session.json
```

Optional start arguments: `--context-file`, `--target` (descriptive label only), repeated `--preserve 'literal'` for exact strings the final prompt must retain, `--max-questions 3` (0–10). Default mode is rewrite. Default packet ceiling is 16000 characters; `packet --max-chars N` changes that ceiling. This is a character guard, not a token measurement.

Worker result must be a JSON object with exactly `status`, `question`, `prompt`:

```json
{"status":"clarify","question":"Which audience should this report address?","prompt":""}
```

```json
{"status":"ready","question":"","prompt":"Write a report for ..."}
```

`accept` prints a clarification question only, or nothing when ready. `render` prints only the accepted prompt. Commands fail with exit 2 and a compact stderr message on invalid input/state. No state is written after rejected input. Only one result may be accepted per worker turn. `answer` is valid only after an accepted question. `finalize --session ...` cancels the pending question, exhausts the question budget and requests a final worker turn with unresolved essentials as placeholders; it does not manufacture a prompt.

Checks enforce schema, state transitions, question budget, nonempty output, exact preservation strings, and no whole-output code fence. They cannot prove semantic fidelity, useful questions, safety or quality. Have the chat check those before accepting results. A literal-preservation check is only applied to a ready prompt. Quote delimiters and JSON serialization help distinguish data; they cannot guarantee injection resistance.

For ordinary chat use, skip JSON and the script. Invoke `$prompt-workbench Rewrite: ...` or `$prompt-workbench Chat: ...`. `finalize` returns the prompt. A newly installed filesystem skill may require the app to refresh its skill catalog; this build does not prove immediate UI discovery.
