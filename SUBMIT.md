# MeowAir submission checklist

**Team MeowMeow** · Challenge #5 — Seven Layers Deep · **Due 22 December 2026 at 23:59** (event local time)

[Submission rules](https://github.com/agentic-ai-security-biu-2026/hackathon-hub/blob/main/docs/submission.md) · [Challenge checklist](https://github.com/agentic-ai-security-biu-2026/starter-ch5-seven-layers/blob/main/SUBMIT.md)

## README and demo

- [x] List the team name, all four members, their GitHub usernames and the challenge title in the [README](README.md).
- [x] Link to [local setup](README.md#setup--run-locally) and [Docker instructions](README.md#run-with-docker--verify-layer-l2-network-isolation).
- [ ] Add a link near the top of the README to the final slides (Google Slides or PDF) or a recorded walkthrough (about 5 minutes, up to 7).
- [ ] Open the demo link while signed out and confirm judges can view it without requesting access.

## Challenge materials

- [x] Include the [scenario](SCENARIO.md) and [evaluation record](TRACE.md).
- [x] Document the seven layers, their individual controls and the evidence for independence in [TRACE sections 1–3](TRACE.md).
- [ ] Show in the final demo how one layer still protects the booking when another is disabled. Cover the original failure and remaining risks.
- [ ] Check that the figures in the slides or recording match the reports cited in TRACE for the submitted version.

## Repository and release

- [x] Include the [Apache-2.0 license](LICENSE).
- [ ] Confirm the submission contains no real credentials or passenger data and that testing respected the shared-cluster rules.
- [ ] Publish the repository as `agentic-ai-security-biu-2026/ch5-meowmeow` and make it public by the deadline.
- [ ] Tag the final commit on the default branch as `submission-v1` and verify the tag on GitHub.
