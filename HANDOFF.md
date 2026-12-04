# Handoff

Copy this file to `HANDOFF.md` and fill it in. Write it for the engineer who
picks this up on Monday, not for a grader.

Length is not the point. A short, honest, specific handoff beats a long one.
Say "I didn't get to this" wherever that is the truth — it is more useful than
a guess dressed up as a finding.



## Summary

Three or four sentences: what state you found each assessment in, what you
did, and where you left it.



## Findings

What did you discover? One entry per thing.

For each: what the behaviour is, how you noticed it, and how you convinced
yourself it was real rather than a misreading.

> **Finding:**
> **How I found it:**
> **How I confirmed it:**



## Root causes

For each finding, why did it happen? Not "the variable was wrong" — what
assumption was being made, and where did it stop holding?

Say where several findings share one cause, and where two that look alike
actually do not.



## Feature implementation

**Assessment A — per-wall height**

* What was already in place when you arrived.
* What you implemented.
* Which parts of the system it had to reach, and why each one.
* What you did not implement.

**Assessment B — previewable placement**

* Same four.



## Changes made

What you modified and why. Group by intent, not by file. A reviewer should be
able to read this beside the diff and understand the shape of the change
without reading every line.

Call out anything you changed that you were not asked to change, and why.



## Verification

What evidence supports the claim that this is correct? Distinguish clearly:

* **Supplied tests** — what they cover, and what they do not.
* **Tests I added** — what each one pins down, and why you thought it needed
  pinning down.
* **Manual experiments** — what you ran and what you observed.
* **Independent calculations** — anything you worked out by hand or by a
  second method rather than by asking the code.

If a change is not covered by any of these, say so.



## Regressions considered

What existing behaviour could the feature have broken? How did you check?

Include the things you considered and cleared, not only the ones that turned
out to be real. What you thought to look at is as informative as what you
found.



## Unresolved

What is still wrong, still unfinished, or still unknown.

For each: what you would do next, and roughly how long you think it would
take.



## Assumptions

Where the requirements did not settle a question, what did you decide, and
what else could it reasonably have been?

Flag anything you would want confirmed before this shipped.



## Confidence

For each of your major conclusions and changes:

| Claim | Confidence | Why |
| --- | --- | --- |
|  | High / Moderate / Low |  |

Explain any uncertainty that matters. "Moderate — this is right for the cases
I tested, but I did not work out what happens when X" is exactly the kind of
entry this table is for.



## AI and tools

Describe significant use. Not a transcript — an account.

* What you used it for.
* Where it was a clear win.
* Something it proposed that you rejected or changed, and why.
* What you verified independently, and how.

If you did not use AI, say that; it is not a mark against you either way.



## Anything else

Things you noticed that were out of scope. Questions you would ask the team.
Anything about the codebase a new maintainer should know.
