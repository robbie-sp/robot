---
name: visual-design
description: How to explain a design, plan or change visually first. Load when writing or reviewing a design document, a plan, or a pull request description.
---

Explain through visuals wherever a visual is clearer than prose. Prose carries only the reasoning the visuals cannot. Short code excerpts only for key interfaces.

1. **Choose the kind of diagram by what it shows**: structure, flow, state or sequence. Use a mockup for anything the owner will see; write a UI mockup as a plain-text wireframe in a fenced block (the client shows an `html mockup` block as code).
2. **Write Mermaid in Markdown.**
3. **A change whose behaviour is visible shows it before and after.** Capture them with the repository's Playwright visual record, as its README says or routes to; the `pull-request` Skill says how they reach the description. For a UI change, load `ui-verification` and read the images before claiming how they look.
4. **Write prose only** for the reasoning the visual cannot carry.
