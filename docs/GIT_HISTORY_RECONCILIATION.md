# Git history reconciliation

## Review status

Prepared on 1 December 2026 (Asia/Singapore). The requester explicitly confirmed:
**"Both contributed to all four"** candidate commits. Both verified co-authors
were added only to those four commits. This is the requester's confirmation of
genuine collaboration, not an inference from repository activity.

Original main: `e19b025560ea2b015f848ae28768606cf22d74c3`. Rewritten historical tip: `d559fb3a6398d2618b299a3e7bc90159287917c3`.
Review branch: `review/coauthor-attribution-2026-12-01`. **Main has not been rewritten. Repository owner
`dhevakash` must approve the exact final review tip before main replacement.**

The published annotated backup tag `backup/pre-coauthor-attribution-2026-12-01-e19b025` remains intact and points to the
original main. Retain it permanently. Original historical commit URLs remain
reachable through this tag; no submitted academic artifact needs modification.

## Verified identities and added trailers

```text
Co-authored-by: Felix <tngqilongfelix@gmail.com>
Co-authored-by: Ryan <54059588+ri3n@users.noreply.github.com>
```

Emails were read from GitHub commits whose API author associations identify
[felixxtng](https://github.com/felixxtng) and [ri3n](https://github.com/ri3n),
respectively. They were not guessed. Identity evidence:
[Felix commit](https://github.com/felixxtng/RallyMirror/commit/f2ffd5e0996210ccc913021ec5b7e34b59b22162),
[Ryan commit](https://github.com/ri3n/data-vis-lab2/commit/f912dc253c31dfa02ee0ad70cfa215fe039dea28).
These verify commit email association, not independent proof of project participation.

GitHub's rendered commit pages now independently resolve all four rewritten
commits to **footballerpilot34, felixxtng and ri3n**, preserving the original
primary author. [Observed identity evidence](../evidence/git_history/github_identities.json)
records each checked commit URL and the three GitHub login identities.

The review branch is published for owner inspection. Its automated
[Actions runs](https://github.com/dhevakash/INF2003_P3-84_HawkerFlow/actions?query=branch%3Areview%2Fcoauthor-attribution-2026-12-01)
are separate from original historical test runs. Consult the latest run for the
exact proposed review tip; no historical CI result is transferred to a new SHA.

## Complete original-to-rewritten commit mapping

All 32 original main commits are included, including unchanged commits:
25 changed hashes and 7 unchanged hashes.
Only four messages gained trailers; other changes are descendant parent references.
Authors, committers, their dates/timezones, existing messages/trailers, tree objects
and merge-parent order were retained. The signed initial commit is unchanged.

Machine-readable mapping: [GIT_HISTORY_COMMIT_MAP.csv](GIT_HISTORY_COMMIT_MAP.csv).

| Original commit | Rewritten commit | Added co-authors | Original author / subject |
|---|---|---|---|
| `8f9d56cc7e81ad30884e779b190029fbd3792d40` | `8f9d56cc7e81ad30884e779b190029fbd3792d40` | None | Aruna Pressanna Dhevakash / Initial commit |
| `6d7fa8f29a5a6a379cef36d9ead2f9e340d3bf12` | `6d7fa8f29a5a6a379cef36d9ead2f9e340d3bf12` | None | dhevakash / First Commit |
| `5f15f7218db09d61782e629d7c67ea1f4d658f55` | `5f15f7218db09d61782e629d7c67ea1f4d658f55` | None | dhevakash / second commit |
| `803494bfe8026cf4d0a3a39fa3350935c5a7517e` | `803494bfe8026cf4d0a3a39fa3350935c5a7517e` | None | dhevakash / Advanced Features |
| `05886e13b8d088b333d3988895092bb1e78a36c1` | `05886e13b8d088b333d3988895092bb1e78a36c1` | None | dhevakash / Updates |
| `09e26a89681fb3d946f4465019b227bacdab1aed` | `09e26a89681fb3d946f4465019b227bacdab1aed` | None | dhevakash / added yelp |
| `4a687014c47511df363937762878266f0fd0f0cb` | `4a687014c47511df363937762878266f0fd0f0cb` | None | sleepyrf / order UI, menu/ingredients manager |
| `f017b2bb7990114a6e8f0b886c9740711f80a2a5` | `aa68aa7eedd5f7979381d396b06fc29fb700ee57` | Felix;Ryan | footballerpilot34 / step one completed |
| `d37b593570a66c44dc6e5446a92ad079b7792d48` | `70301a8b71b2afcf29967e846959caa155561b8a` | None | sleepyrf / Merge branch 'main' of https://github.com/dhevakash/INF2003_P3-84_HawkerFlow |
| `14b23672911ddb3f1e818b88e7cd081f4ab98a26` | `f4d3824b0f7637bdd1928e3fba0208e7351051a3` | None | sleepyrf / forgot to add these 2 |
| `0d542fdfce88eb584b71eab1eb0068d63d031178` | `4aad9fe75c99bcdf4e5d3c026a1b296db50a311f` | None | sleepyrf / Past orders / Feedback |
| `f7494d2f2977b17ec91b7272f01e8bab741abb7d` | `41755a67439ffd07233291637125e1d20aa8ff7c` | Felix;Ryan | footballerpilot34 / 2,3,4 DONE, (Minor Bug Fixing Remaining) |
| `5afd8745b9aefe0727eaa01a89acb9e3ab810468` | `c2f20887aab19cd9cd9e63a76e4a2dbbc9e6765f` | None | sleepyrf / Merge branch 'main' of https://github.com/dhevakash/INF2003_P3-84_HawkerFlow |
| `9fc620f8d6de07998ee2c16a7ac699203413f647` | `ded13977aeec8bb519c103d7be664f85c0b7b046` | None | dhevakash / change3 |
| `8080bf4e1f64f321096de98afc5ac60c596cbcae` | `aade5d0943f83e4aa72f718f39ee18e6e6c4e86f` | None | dhevakash / updates on graphics |
| `102b408df996454b71590cb2a00741544e89390a` | `f907c5180704b739c132f1e1b3acbcbdb08f91eb` | None | dhevakash / sentimental analysis and more |
| `23f34c343a2b1ca37bd756ac7831109165fa15c7` | `065d716a059f2e6a242b7e29ad5d02309aef3f02` | Felix;Ryan | footballerpilot34 / Consolidate approved database work and reconcile demo emails |
| `640c44b33b3624f883609e17bbb454f244a3649a` | `73a37fafb736bb8c274973bccbf2a04d5ed65cff` | Felix;Ryan | footballerpilot34 / docs: consolidate verified presentation evidence and deployment readiness |
| `0bf40aa145bc9bdd49dd23c5faccce9c2e3fd34c` | `2c3c1540a69a395af9a5930ad1c3700edf20dca3` | None | footballerpilot34 / feat: consolidate verified database evidence and ARM64 production readiness |
| `bbb9eb9b6c9c2cbee57d45b24cf959dd1c62a11c` | `929373a5bf8d1ae783f8c10bab58a94f358763dc` | None | footballerpilot34 / feat: release HawkerFlow with trusted IP HTTPS and rotated accounts |
| `5c082139ae970c75bc32c75ef137454b1819f8ed` | `c229f6a3086491c21ce7c5952d303bd4538c2ed5` | None | footballerpilot34 / fix: keep published release evidence checksums stable across platforms |
| `ab086e03100ab59652c7d586d9d332beddb3b2d5` | `00353cf2db45bc594e800b8805aa8ae5d83b47fc` | None | dhevakash / Fix HawkerFlow QA findings and verify release candidate |
| `bba02d663647c9bb546bb797aac8680f8a1b722a` | `6643facf34633af3925ba8f1eda3e02c3c386269` | None | dhevakash / Document Phase 8C completion and owner deployment handover |
| `fec663346d78047b15ef2cf5965413336124c66f` | `592db3d1f8ea8e7d85cfc599a50c1f60375102ac` | None | dhevakash / Point Phase 8C handover to local main |
| `476f2dfbaab2cff9d382bcd10cc6fdc856c09a77` | `c311af04dea5fb753d408f5aab346b316bb3edaa` | None | dhevakash / Prevent homepage flash during session restoration |
| `5e219e8e89e1437a13401f9d4fe94d8d02e91035` | `977a711571de8263ab392f1b6dadfee27beb5a1a` | None | footballerpilot34 / docs: synchronise Phase 8D domain and Cloudflare infrastructure |
| `f6e4028b04f8909e291204e7eb6a1127a0910d6c` | `d4ec8aa76ac6925b8b811560671c49c9b79848d6` | None | footballerpilot34 / merge: integrate Phase 8A-C fixes with Phase 8D domain infrastructure |
| `3f914e21e79dab8333672c883da3f5ac4afd08fd` | `5c07ff05cb64971ee54f2f19d95e1882c1448153` | None | footballerpilot34 / docs: record final Phase 8 integration verification and deployment handover |
| `52777174f0bbb5bb4181a0e19265fee9187b794c` | `dc085adb090569869b137cd2f9c66ae5009e02f6` | None | footballerpilot34 / docs: record verified Phase 8F final production release |
| `228eb9438f946b167c7897fd26a49d41284b7b39` | `f1e0f12b883cd7777c4df3dffcbb7851aff7682d` | None | footballerpilot34 / test: make 3D device capability independent of CI host CPUs |
| `9793c81882f112d3d077b61b46143eed10902fea` | `c5a2a735fcb680138c96e5324ac9680a9a3d3d1c` | None | footballerpilot34 / docs: finalise README for academic submission and public portfolio |
| `e19b025560ea2b015f848ae28768606cf22d74c3` | `d559fb3a6398d2618b299a3e7bc90159287917c3` | None | footballerpilot34 / docs: publish authorised lecturer demonstration accounts |

## Verification and preserved contents

Machine-readable evidence: [verification.json](../evidence/git_history/verification.json).

- All 32 original/rewritten commit tree objects are identical, not just the final tree.
- Every parent edge and parent order matches under the complete mapping. All original
  authors/committers, timestamps and non-target messages remain byte-identical.
- The rewritten historical tip has exactly the original tree
  `f135e0ecdf0f5f7fd52c2c0364e098b8648651c0`.
- 413 original files remain unchanged in the review worktree; canonical
  Git blobs and SHA-256 fingerprints are included in the verification evidence.
  This covers application code, database schemas/migrations, dependencies, test code,
  datasets, benchmark raw JSON/CSV, statistical tables, charts, diagrams and deployment
  configuration. Git clean filters account for Windows checkout line endings.
- 21 affected Markdown files retain their complete original bodies
  byte-for-byte, with appended equivalent-hash notices only. No measured result,
  original test result or historical deployment identifier was replaced.
- No application/runtime change exists, so functionality was checked by exact source
  identity rather than new production tests. No database, AWS, Cloudflare, Nginx,
  secret, certificate, production process or benchmark workload was accessed or changed.

## Reference reconciliation inventory

The original tracked tree was scanned for full and abbreviated (7-40 hexadecimal
characters) affected hashes across all UTF-8 text files, including source/configuration
and evidence. Historical JSON records and verification-script constants deliberately
retain original hashes and exact bytes. This inventory and the complete mapping resolve
them without retroactively claiming rewritten commits were deployed/tested. Submitted
binary academic artifacts and all non-text files remain byte-identical.

| File | Handling |
|---|---|
| `README.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/FINAL_PROJECT_FACTSHEET.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/PHASE7B1_PREDEPLOYMENT.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/PHASE7C_ARM64_DEPLOYMENT.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/PHASE8C_DEPLOYMENT_HANDOVER.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/STATUS.md` | historical-body-preserved; appended equivalent-hash notice |
| `docs/VERIFIED_PROJECT_FACTS.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/CI_UI_CAPABILITY_FIX.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE7B1_COMPLETION.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE7C_COMPATIBILITY_AUDIT.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE7E_COMPLETION.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8A_DISCREPANCY_REGISTER.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8A_FACT_CHECK.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8B_BUG_REGISTER.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8B_TEST_REPORT.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8C_COMPLETION.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8C_REGRESSION_RESULTS.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8D_COMPLETION.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8F_FINAL_PRODUCTION_RELEASE.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/PHASE8_INTEGRATION_COMPLETION.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/TEAM_PRESENTATION_RELEASE.md` | historical-body-preserved; appended equivalent-hash notice |
| `evidence/phase7c_verification.json` | byte-identical; resolved by central mapping |
| `evidence/phase7e_release_evidence.json` | byte-identical; resolved by central mapping |
| `evidence/phase8d_inspection.json` | byte-identical; resolved by central mapping |
| `scripts/verify_phase7e_evidence.py` | byte-identical; resolved by central mapping |

## Reproducible review commands

Run from the review branch after fetching its objects:

```sh
git rev-parse refs/tags/backup/pre-coauthor-attribution-2026-12-01-e19b025^{}
git rev-list --count d559fb3a6398d2618b299a3e7bc90159287917c3
git diff --exit-code e19b025560ea2b015f848ae28768606cf22d74c3 d559fb3a6398d2618b299a3e7bc90159287917c3
git diff --name-status e19b025560ea2b015f848ae28768606cf22d74c3 HEAD
git log --format=fuller --grep=Co-authored-by HEAD
git diff --check e19b025560ea2b015f848ae28768606cf22d74c3 HEAD
```

The metadata rewrite used Git plumbing (`cat-file commit`, `hash-object -t commit
-w --stdin`, `update-ref`) in topological order. It replaced only mapped parent
headers and appended the two confirmed trailers on the four approved commits.
Every generated object's full header/message and original tree were checked.
A separate documentation-only commit adds this mapping and hash-reference notices.
No amend, rebase of the working main branch or history-filter deletion was used.

## Owner approval and publication gate

Review-branch publication does not authorize replacing main. Before replacement:

1. Record the exact final review-branch commit and obtain explicit owner approval.
2. Fetch and verify remote main still equals `e19b025560ea2b015f848ae28768606cf22d74c3`; stop and reconcile if it changed.
3. Verify the remote backup tag still peels to the original main.
4. Only after approval, update main with an explicit expected-hash lease:

```sh
git push --force-with-lease=refs/heads/main:e19b025560ea2b015f848ae28768606cf22d74c3 origin refs/heads/review/coauthor-attribution-2026-12-01:refs/heads/main
```

5. Verify remote main, GitHub co-author associations and Actions results. Teammates
   should preserve any local work before reconciling their clones with rewritten main;
   do not merge an obsolete main lineage back into the rewritten history.

## Limitations

- Owner approval and main replacement are pending. Production remains on its original
  deployed commit; this work does not constitute a deployment or a new production test.
- The mapping covers the complete original main ancestry, not private local agent
  checkpoints or separate unmerged branches. Existing tags/branches are not rewritten.
- Co-authorship reflects the requester's explicit contribution confirmation. Repository
  metadata alone cannot independently establish offline collaboration.
- Old commit SHAs in immutable historical records intentionally remain old SHAs. Use
  the mapping for their metadata-equivalent identities; do not relabel original CI runs.
- GitHub identity recognition passed on all four remote rewritten commits. Actions
  status must be verified against the exact final review tip; main replacement
  still requires owner approval and a fresh remote/backup-tag check.
