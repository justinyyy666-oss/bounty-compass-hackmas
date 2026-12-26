# Bounty Compass
A read-only personal agent for finding public, free, AI-compatible cash-prize opportunities. It performs bounded live search through a Fly Sprites Tavily connector and preserves source links, evidence snippets and missing requirements. It never submits, spends money, claims eligibility or fabricates a win.

Three fixed public queries, at most five results each. Search excerpts are marked REVIEW REQUIRED. The ranking score reflects evidence signals, not a probability of winning. The user must review official requirements before submitting.

## Run
- On a Sprite, configure an approved Tavily MCP connector restricted to this Sprite. Discover the gateway endpoint using the documented `sprite-env connectors find tavily_mcp` command and the provider's usage snippet. Do not export OAuth credentials.
- Set `TAVILY_FLY_GATEWAY` to the actual connector MCP endpoint and run `python3 bounty_compass.py`.
- Output is report.json and report.md. Nonzero exit on connector failure; no fake fallback.
- Offline test only: `python3 -m unittest -v` and `python3 bounty_compass.py --fixture fixture.json --out sample.json`.

No dependencies beyond Python 3. No public service or unlimited polling. No paid model calls. A human verifies the rules and decides whether to participate. The source and demo may be shared only after the author approves publication.
