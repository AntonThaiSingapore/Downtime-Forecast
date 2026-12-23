# Industrial AI Copilot architecture

## Request flow

```mermaid
flowchart LR
    A["Question, machine, horizon and dashboard time"] --> B["Validate and lock answer context"]
    B --> C["Deterministic tool selection"]
    B --> D["Optional live AI tool selection"]
    E["Verified replay archive and pre-replay metrics"] --> F["Read-only analytical tools"]
    C --> F
    D --> F
    F --> G["Findings with evidence IDs"]
    G --> H["Answer with sources and submitted time"]
```

`POST /api/copilot` accepts a question up to 400 characters, one of the five machine IDs, an epoch timestamp inside the ten-day replay, and a 60- or 120-minute horizon. The body limit is 4,096 bytes. A question can name one specific machine, one supported horizon, or a lookback of one minute to 24 hours. The default historical lookback is three hours. Request and response data stays scoped to the submitted instant. [Route](../web/app/api/copilot/route.ts), [question parsing](../web/lib/copilot/question.ts)

| Tool | Evidence used |
|---|---|
| Machine status | The interval active at the answer time, its elapsed state time and logged alarm. |
| Fleet comparison | Valid forecasts and state observations for the five machines at the same instant. |
| Forecast retrieval | Current and previous same-horizon issue times, probabilities and frozen cutoffs. |
| Historical analysis | Clipped machine-state intervals and summed durations in integer milliseconds. |
| Alarm investigation | Confirmed alarm activations through the answer time. |
| Event investigation | Recorded state transitions and the latest six overlapping interval rows. |
| SHAP explanation | Frozen input values and signed probability contributions for two issue times. |
| Anomaly investigation | Latest available machine-specific Isolation Forest score and cutoff. |
| Model information | Frozen classifier and cutoff plus the pre-replay policy comparison. |
| Evidence validation | Availability of a selected CSV line, including closure-dependent readings. |

The app uses the original source keys in the replay archive and the pre-replay October validation tables. Evidence cards show the data source, exact timestamps, decision values, and CSV lines when available. Opening a replay evidence link pauses the dashboard at the answer timestamp. Historical durations use a half-open interval ending at the answer time. Alarm activations count events after the lookback start and through the answer time. [Evidence tools](../web/lib/copilot/evidence.ts), [replay boundaries](../web/lib/replay-view.ts)

## Optional live AI

The local baseline uses deterministic tool selection, including when live AI is unavailable. Once separately approved, live mode requires server settings `COPILOT_ALLOW_LIVE_AI=1`, `COPILOT_OPENAI_MODEL` and `OPENAI_API_KEY`, plus the visitor choosing **Live AI tool selection** on the page. The model must support the Responses API's function calls and structured outputs. The key is read by the server transport. [OpenAI developer quickstart](https://developers.openai.com/api/docs/quickstart)

The first API request allows up to four unique read-only tool calls. Each call uses an empty argument object, so the server supplies the validated machine, time and horizon. The second request returns only a list of IDs already supplied by those tools, and the server verifies the IDs before rendering the corresponding statements. The API receives the question and short tool findings. It uses `store: false` for response storage and limits each response to 800 output tokens. [Agent code](../web/lib/copilot/agent.ts), [official function calling guide](https://developers.openai.com/api/docs/guides/function-calling)

Live usage is limited to one in-progress question and three attempts per minute per server process. The two API requests share a 12-second deadline. A timeout, unavailable provider, invalid model reply or exhausted local limit returns the deterministic answer at the same timestamp. These are local process limits. Deployment planning covers authorization and coordinated limits across instances. The tests run the live orchestration with simulated provider replies. [Server transport](../web/lib/copilot/live.ts), [test report](TEST_REPORT.md)

## Evidence and industrial scope

Saved predictions and anomaly scores describe model outputs. Observations and calculations describe the available log. The tool reports mark possible interpretations as hypotheses, and suggested investigations lead to records an engineer can check. Unknowns remain visible if the machine data or equipment knowledge is unavailable. Document retrieval requires validated manuals or maintenance records for the equipment. The application exposes read-only retrieval tools and keeps playback state in the browser. [Copilot lesson](../learning/14_INDUSTRIAL_AI_COPILOT.md)
