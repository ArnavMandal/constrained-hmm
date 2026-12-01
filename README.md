# Inferring hidden tactics from incomplete alerts

Can an analyst recover the hidden tactic at each time step more accurately by ruling out certain paths? This NumPy experiment compares two Viterbi decoders on identical synthetic observations. The five labels draw on the MITRE ATT&CK vocabulary. Their order, frequencies, and alert model are assumptions of this experiment. They have no empirical calibration to APT28 incident telemetry.

## Reproduce

With Python 3 and NumPy installed, run the following from this directory.

```sh
python demo.py --seed 28 --sequences 2000 --out rerun.csv
```

The included results.csv contains the original 18 comparisons. The experiment ran with NumPy 2.3.5. Each row reports per-step accuracy and a paired difference in percentage points. Each scenario uses 2,000 independent traces of 24 steps and reuses those traces across nine corruption settings.

## How it works

1. Simulate a trace starting at initial access. At each step the tactic stays put or advances with probability 0.22 until it reaches exfiltration, where it stays. The ordered scenario progresses through initial access, execution, persistence, lateral movement, and exfiltration. In the alternate scenario, 80% of departures from execution skip persistence.
2. Emit one coarse alert category per step (entry, process, configuration, cross-host, or transfer). Independently replace it with a uniformly chosen incorrect category with probability 5%, 25%, or 45%. Independently hide 0%, 30%, or 60% of alerts. A missing alert leaves a known time slot and contributes zero log evidence. Both decoders know the corruption rate.
3. Decode the most probable full path. Both decoders start at access and share the same emissions and baseline transition scores. The plain decoder already favors staying in place or advancing one stage. The constrained decoder only permits those two moves. It assigns forbidden edges a log score of negative infinity and preserves scores on allowed paths without row normalization. This isolates the effect of restricting the search. Starting both models at access holds the initial prerequisite constant.
4. Score each decoded step against its hidden label. For uncertainty, compute the gain separately for each independent trace. Each interval is the mean paired gain plus or minus 1.96 standard errors. Intervals describe simulation variability within that setting.

## Findings

| Scenario | Missing | Wrong among visible (nominal) | Plain | Constrained | Gain (95% interval), pp |
|---|---:|---:|---:|---:|---:|
| Ordered | 30% | 25% | 84.30% | 86.31% | +2.01 [1.71, 2.32] |
| Ordered | 60% | 45% | 57.54% | 61.63% | +4.09 [3.45, 4.72] |
| Optional persistence | 0% | 5% | 97.90% | 95.57% | −2.32 [−2.47, −2.18] |

When persistence is skipped, the constrained decoder must insert it somewhere to reach lateral movement. Reliable observations can therefore expose the cost of an incorrect prerequisite. At high corruption, other correct restrictions can still yield a net gain even in the optional-persistence scenario. Absolute accuracies depend on trace length, the absorbing final state, assumed transition scores and synthetic emissions.

## Research extension

Keep these traces as a small reference case for a Conin implementation. Compare the strict rule with a constraint set that explicitly allows skipping persistence. Select between them on validation traces, then evaluate on separate traces with different skip rates. The current implementation uses NumPy throughout.

[MITRE ATT&CK APT28 group profile](https://attack.mitre.org/groups/G0007/) · [Sandia Conin toolkit](https://github.com/sandialabs/conin)
