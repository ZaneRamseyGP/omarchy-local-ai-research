# Research log

## 2026-12-30 · v0.1.0

[Study 001](studies/001-inventory/) compares three ways to find marked fields on an M1 Max running Omarchy Linux. The first snapshot contains five full-prompt runs, 25 Pi searches and 25 ranked shortlists. It includes failures, strict formatting scores and the 200,000-token completion log.

The release runner was checked separately with a full 8,192-token prompt and with both search workflows on the 200,000-token source. These smoke tests are outside the reported 55 runs.

## Questions for replication

- How much does field order affect direct recall?
- How often do search methods miss evidence when the question and the source use different words?
- What happens when documents contain conflicting values or the answer is absent?
- How do repeated trials compare with a simple field parser, including memory and startup costs?
