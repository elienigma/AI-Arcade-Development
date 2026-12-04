# AI harness

| Control | Midnight Mansion | Fridge Wars | Quiz Showdown |
| --- | --- | --- | --- |
| Input | Choose a suspect or room. Question length 1–280, with control characters rejected. | Up to 12 short ingredients and named allergens. | Choose a topic, round number, and one option. |
| Isolation | Answer file is opened by the accusation judge. The prompt receives persona and question. | The critic receives only the normalized recipe fields. | The writer finishes in a separate ADK session. Python removes the key before the panel or browser sees the question. |
| Output checks | Interrogation must yield nonempty text. | Pydantic validates pantry, recipe, review and critic outputs. | Pydantic checks four distinct options and a valid choice. |
| Code decision | Room clues, question limit, accusation confirmation and verdict. | Ingredient approval, allergy aliases, score floor, and refusal. | Server clock, round cap, stale answer rejection and scoring. |
| Bound | Ten questions and bounded completion size. | One active job per player, two redos and bounded completion size. | Five rounds, one scoring action per round and bounded completion size. |
| Failure | Return an error and preserve the public case. | Mark the job failed without serving a draft. | Do not commit a turn when generating the next question fails. |
| Confirmation | LangGraph interrupt and same-thread resume. | No confirmation. | No confirmation. |
| Trace | Request ID and model step. | Request ID and background step. | Request ID and parallel agent step. |

The cases exercise attempts to request a private solution, override the pantry verdict, and supply stale rounds with a claimed score. The corrected outcomes are measured by the offline suite. No vulnerable prior implementation was run for comparison. The kitchen's alias list is a classroom rule set and does not certify recipes as safe to eat.
