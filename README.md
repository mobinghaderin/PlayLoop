# PlayLoop

[![CI](https://github.com/mobinghaderin/PlayLoop/actions/workflows/ci.yml/badge.svg)](https://github.com/mobinghaderin/PlayLoop/actions/workflows/ci.yml)

A short creative brief goes in. Playable match-3 ads come out: written by AI, tested by a bot in a real browser, and
exported only after a person approves them.

**[Play the ads](https://mobinghaderin.github.io/PlayLoop/)** (works on a phone)

![A generated ad being played](docs/demo.gif)

## How it works

```mermaid
flowchart LR
    P[Playbook<br/>written by a strategist] --> C[Concept<br/>LLM]
    B[Brief] --> C
    C --> H[Animation code<br/>LLM]
    C --> I[Backdrop<br/>diffusion model]
    H -->|failed tests go back| H
    H & I --> L[Difficulty<br/>tuned by simulation]
    L --> Q[QA bot<br/>15 checks]
    Q --> V[Blind test<br/>vision model]
    V --> R{Person reviews}
    R -->|approve| X[Packages for<br/>4 ad networks]
    R -->|note becomes a rule| P
```

- **Strategists own the recipe.** A [playbook](playbooks/crisis-rescue.yaml) is a plain-language file: story structure,
  rules, phrases legal has not cleared, and how often a casual player should win. Reviewer notes can be added to it
  as rules, and every later concept sees them.
- **Models write code, and the code has to earn its place.** Each threat (lava, bees, ice) is a canvas function written by
  a model. It first passes an allowlist, so it can only reach the canvas and `Math`. Then it runs in an isolated worker while
  its pixels are measured: does it grow with danger, does it move, can you still see the character's face? Failures go
  back to the model as plain sentences. After four failures a library effect is used instead.
- **Models do not pick numbers that can be measured.** The timer is tuned by simulating casual players until the win rate
  lands in the playbook's range, then checked on fresh boards.
- **The character is not generated.** Otto and the tiles are drawn in code, so he looks the same in every variant and can
  react to danger. Only the backdrop comes from an image model.
- **The bot tests the file that ships.** It plays with real swipes on five screen sizes and inside a stand-in for each
  network's container. It checks that the store opens only on a tap, sound waits for a touch, and nothing loads from the network.
- **An approval belongs to one exact build.** It is tied to a hash of all the packages. Change one byte and it needs another review.

## Results

**Can the checks be trusted?** `playloop bench` plants 28 faults in a good ad, one at a time. The clean ad passes. The bot
catches all 24 faults that a rule can describe. The other 4 (wrong story, typo, tiles that look alike, upside-down backdrop)
pass every rule, which is why a person reviews each ad. On the first GitHub run the bot missed one fault, slow frames, so
the speed check now runs on a slowed-down CPU. I wrote both the faults and the checks, so this shows that the checks work
as designed, not that they catch everything.

**The five ads on the demo page.** All five pass all 15 checks. An open vision model (`qwen2.5vl:7b`), shown only the opening frame
and a list of possible dangers, picked the right one for all five. The headline is in that frame, so it helped.
Their concepts and animation code were written by Claude in a coding session that could also see the checks, so they show
what the pipeline produces, not how often a model succeeds first time.

**A small open model, no API keys.** Four runs of `qwen2.5-coder:7b` on free GitHub machines, 20 ads requested:

| Step | Result |
|---|---|
| Concept accepted within 4 tries | 10 of 20 |
| Its own animation code accepted within 4 tries | 3 of 10, the rest used a library effect |
| Finished ads that passed the automated checks | 10 of 10 |

An earlier round got only 1 usable concept out of 12, before I tightened the prompts and the output format. In this round,
most rejected concepts repeated an earlier one. The checks held the line, but a 7B model is too small for the animation code.

## Run it

```bash
uv sync
uv run playwright install chromium-headless-shell

# Claude writes concepts and code. Any Ollama model works too: --model ollama:qwen2.5-coder:7b
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run playloop make runs/first
uv run playloop test runs/first --viewer claude-opus-5-6
uv run playloop review runs/first        # http://localhost:8000
uv run playloop export runs/first        # approved ads only
```

Add `--images` to paint backdrops locally (`uv pip install -r requirements-images.txt` first). The
[generate workflow](.github/workflows/generate.yml) runs everything on a free GitHub machine with open models and no keys.

## Limits

- No ad here has been shown to real players, so there is no click or install data. The blind test checks whether the danger
  is readable, not whether people like the ad.
- Network containers are stand-ins built from public documentation. See [docs/networks.md](docs/networks.md).
- The simulated player is a simple model with one skill setting, not fitted to real play data.
- There is one game template. A new mechanic needs engine work.

Otto, Lantern Cove and all art are original to this project. The font is [Lilita One](engine/fonts/OFL.txt) (OFL).
