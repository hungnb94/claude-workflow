# Mikado Method references

Read by `mikado-method` when the user asks where a rule comes from. All links were read on 2026-12-23.

The method comes from the book *The Mikado Method* by Ola Ellnestam and Daniel Brolund. Only the section headings of its
chapter 3 were readable, so no rule here cites the book. The authors' article below is the closest primary source.

## Sources

| Short name | Source | Kind |
|---|---|---|
| Authors | [Ellnestam and Brolund, Methods & Tools](https://www.methodsandtools.com/archive/mikado.php) | Article by the method's authors |
| Carlo | [Nicolas Carlo, Understand Legacy Code](https://understandlegacycode.com/blog/a-process-to-do-safe-changes-in-a-complex-codebase/) | Practitioner article |
| Noback | [Matthias Noback, Refactoring: The Mikado Method](https://matthiasnoback.nl/2021/02/refactoring-the-mikado-method/) | Practitioner article |
| WellAged | [WellAged.dev, The Mikado Method in the Age of AI Agents](https://wellageddev.pages.dev/posts/mikado-method-ai-agents/) | Essay, partly written with AI; weakest source |

## Rules

`Repo choice` marks a rule this plugin decided. No source above backs it.

| Rule | Source |
|---|---|
| Write the goal first; it is the start and the test of success | Authors, Carlo, Noback |
| Start from a known working state | Authors |
| Try the change to find prerequisites instead of guessing them | Authors, Noback |
| Turn what broke into prerequisites on the graph | Authors, Carlo, Noback |
| Undo the whole failed attempt; it is not waste | Authors, Carlo |
| Work from the leaves to the goal | Carlo |
| Commit each finished node; you can stop at any commit | Carlo, Noback |
| Keep cleanup out of the graph | Noback |
| Make small changes without the method | Authors |
| Give an agent one leaf; if it needs a sibling, stop and record the dependency | WellAged |
| One change and one check run per attempt, in place of Carlo's timebox of about 10 minutes | Repo choice |
| Stop after a run of attempts without a finished node | Repo choice |
| One approval, then undo and commit without asking | Repo choice |
| Use it for the blocked part of a new feature, `refactor` commits before the `feat` commit | Repo choice |
| Keep `mikado.md` outside the repo and list files before editing them | Repo choice |
| Undo file by file and ban the broad git commands | Repo choice |
| Write a characterization test before changing untested code | Repo choice, from `legacy-refactoring` |
