# Who reported the sign error first?

Zeel Patel, a researcher

**No earlier public report surfaced in the material checked on 31 December 2026.** A public search cannot prove that nobody else noticed it. A dated earlier diagnosis or correction would change this record. Please [send a link](https://github.com/Kapersky1337/big-bench-sign/issues) so it can be credited.

The error and its effects have separate histories. The [2021 implementation](https://github.com/google/BIG-bench/commit/a6bb46d2f397b8d9e9faa495072b48e83803a363) already contained the signed denominator. The tests mark two of the out-of-range negative answers as wrong. That documents the intended behavior. Reporting that both actually pass, and reconstructing a published curve, are different claims.

| What was checked | What turned up |
|---|---|
| [Issues, review threads, file history and public forks](code/methods.md) | All 403 retrieved fork files with the helper still used a signed denominator. Previous fixes addressed list handling and parsing. |
| [Papers, preprints and archived peer review](papers/methods.md) | Related work discusses the metric, the task or the shape of the curve. No earlier diagnosis of this sign error appeared in the checked material. |
| [PubPeer record](https://pubpeer.com/publications/F70BEA526A5DD5481409F97488B198) | The arXiv DOI was unlisted when checked. The new record showed zero previous comments. |

[Search terms and returned counts](code/queries.tsv) · [Coverage by record type](code/scan.json) · [First public commit of this audit](https://github.com/Kapersky1337/big-bench-sign/commit/fadaeb7eff54ea616de34bf38742acc67d5024ea)

This is a record of a search, with gaps in event dates, public indexing and reachable sources. A private email, a deleted post, a fork beyond the indexed default branches or an unindexed preprint could all predate this audit.
