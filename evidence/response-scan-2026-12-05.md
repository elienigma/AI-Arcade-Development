# AI Arcade response scan

On December 5, 2026, an isolated local practice stack used disposable data and the existing backend code. The scan checked 42 public gateway responses and found no private fields or values in the sampled bodies.

| Coverage | Responses |
| --- | ---: |
| Health, setup availability, account profile, registration, login, refresh, forgot, invalid reset, and sign-out | 11 |
| Midnight Mansion creation, saved state, room movement, search, file consultation, interrogation stream, accusation, and verdict | 8 |
| Fridge Wars creation, cooking, and polling through the served result | 13 |
| Quiz Showdown creation, saved state, and all five answers | 7 |
| Three leaderboards | 3 |

The scan parsed JSON and newline-delimited interrogation events and inspected nested fields and string values. It checked for the disposable email and password, password hashes, credential and token fields, stack traces, and game-specific private state such as the quiz answer key and mystery solution. The kitchen finished with status `served`. The setup endpoint returned 404 in this practice configuration, and the reset test used an invalid code. Session cookies are carried separately in response headers.
