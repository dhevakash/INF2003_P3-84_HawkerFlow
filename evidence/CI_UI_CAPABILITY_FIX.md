# CI UI device-capability fixture correction

29 November 2026. Failed source: `52777174f0bbb5bb4181a0e19265fee9187b794c`.
[Exact failed job](https://github.com/dhevakash/INF2003_P3-84_HawkerFlow/actions/runs/46271955598/job/141374632921).

The Node 22.23.5/Ubuntu 26.04 job passed Python tests and installation, then ran
104 UI tests: 103 passed, one failed. `experience.test.mjs:105` expected pixel ratio
1.25 but received 1 in “3D settles to zero queued frames; rotation, pause and
lifecycle work”. No other UI failure occurred.

Classification: **environment-dependent test fixture**, not an application regression
or obsolete product assertion. The app intentionally selects compact rendering for
width below 760 or hardwareConcurrency at most four. The fixture fixed desktop
width and devicePixelRatio but omitted hardwareConcurrency; jsdom 26.1.0 delegates
that property to `os.cpus().length`. The desktop expectation therefore depended
on the runner's CPU allocation. The original CI log did not print that allocation.

Reproduction: temporarily setting the original fixture to two cores reproduced the
exact `1 !== 1.25` failure in the single affected test; that temporary change was
replaced by the correction. Baseline experience tests passed on the local host.

Correction: make CPU capability an explicit fixture input, default eight cores for
the existing desktop case. Preserve its strict 1.25 assertion and all animation/
lifecycle assertions. Add a two-core desktop case checking ready state, ratio 1
and disabled antialiasing. Existing mobile coverage remains unchanged.

Verification: `npm.cmd test --prefix tests/ui` passed **105/105**, zero failures,
skips or cancellations, on local Node 26.3.0. GitHub's Node 22 run is a separate
verification, not inferred from the local result. No application, dependency or
workflow configuration changed; no failures were suppressed. Only the fixture
and this evidence file are committed. No production access, database changes,
benchmarks or redeployment were performed or required.


## Commit history reconciliation

Commit identifiers above retain their original historical meaning. A co-author-only history rewrite has equivalent identifiers below; **the rewritten commits were not newly deployed or tested by those historical checks**. Source trees and benchmark measurements are unchanged. See the [complete mapping and verification](../docs/GIT_HISTORY_RECONCILIATION.md).

| Original identifier | Rewritten equivalent |
|---|---|
| `52777174f0bbb5bb4181a0e19265fee9187b794c` | `dc085adb090569869b137cd2f9c66ae5009e02f6` |
