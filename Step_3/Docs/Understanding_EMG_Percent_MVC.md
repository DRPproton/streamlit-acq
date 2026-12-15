# Understanding EMG as a Percentage of MVC

## A plain-language guide for non-engineers

> **What this document is about:** How `express_as_percent_mvc(data, mvc_value)` converts the RMS waveform for one facial muscle from millivolts (mV) to a percentage of that participant’s recorded maximum voluntary contraction (MVC) reference.

## 1. The Big Picture

Suppose a participant’s cheek muscle has an MVC reference of 0.100 mV. An RMS measurement of 0.025 mV is one quarter of that reference, so we report it as **25% MVC**. The percentage describes recorded electrical amplitude relative to a calibration measurement. It does not mean that the participant used exactly one quarter of their possible muscle force.

This is the last conversion in the study sequence: **raw voltage → FIR band-pass → comb band-stop → moving RMS in mV → %MVC**. Use the reference from the study’s MVC extraction for the same participant and muscle. The function does not estimate MVC from the highest point in the waveform.

## 2. How the Code Flows (Quick Map)

| Input | What the function does | Result |
|---|---|---|
| One RMS waveform | Copies the array and checks its shape and values | A working waveform; the original mV channel stays available |
| One MVC reference | Converts it to a number and checks that it is positive and finite | A single reference used for the entire waveform |
| Waveform and reference | Divides each sample by one percent of that reference | One %MVC value per original sample |

## 3. Step-by-Step Explanation

### Step 1: Prepare the two inputs

```python
rms = data.copy()
mvc = float(mvc_value)
```

The function expects a NumPy array named `data`. Inside the function, `rms` is the working copy. Converting `mvc_value` to a float gives a single number; it does not convert units. If the waveform is in mV, the reference must already be in mV too.

### Step 2: Check the waveform and the reference

The array must contain at least one sample, have one dimension, and contain only finite values. The MVC reference must be finite and greater than zero. A zero reference would make a percentage undefined.

These checks cannot identify the participant, muscle, or units. They also do not reject negative samples. The expected input is nonnegative because it comes from the RMS stage. If a percentage is negative, check that you passed the RMS waveform rather than the signed FIR or comb output.

### Step 3: Calculate one percentage per sample

```python
return rms / (mvc / 100.0)
```

This matches the study’s AcqKnowledge **Waveform Math → divide by MVC value/100** operation. The parentheses matter: the divisor is **one percent of the reference**. For a reference of 0.100 mV, one percent is 0.001 mV. A 0.025 mV sample therefore contains 25 such units. The function returns the number **25**, meaning **25% MVC**; do not multiply it by 100 again.

## 4. A Concrete Example

Using the same 0.100 mV reference for four successive samples:

| Sample index | RMS voltage | Returned value | Interpretation |
|---:|---:|---:|---|
| 0 | 0.000 mV | 0 | Zero RMS amplitude |
| 1 | 0.025 mV | 25 | One quarter of the recorded reference |
| 2 | 0.100 mV | 100 | Equal to the reference |
| 3 | 0.125 mV | 125 | 25% above the reference |

If you plot the two waveforms, the peak is at sample 3 in both. Only the numbers on the vertical axis change. A value over 100 is retained because the calibration reference is not a ceiling.

## 5. Glossary of Terms

| Term | Plain-English meaning |
|---|---|
| RMS waveform | The nonnegative electrical amplitude calculated by the preceding moving RMS step. |
| MVC reference | The electrical amplitude representing 100% for this participant and muscle under the study’s calibration procedure. |
| %MVC | RMS amplitude expressed as a percentage of that reference. |
| mV | Millivolts, the voltage unit used for both the study waveform and its reference. |

## 6. Parameter Quick Reference

| Parameter | What to supply | Lab check |
|---|---|---|
| `data` | Full, real-valued RMS NumPy array for one muscle | Select the RMS channel in mV, before conversion to percent. |
| `mvc_value` | Positive MVC reference in the same units as `data` | Pair ZM with that participant’s ZM reference and CS with their CS reference. |

## 7. Summary: One Sentence Each

1. Choose the participant, muscle, and matching reference.
2. Divide every RMS voltage by one percent of that reference.
3. Keep the resulting %MVC waveform alongside the RMS waveform in mV.

## 8. Notes on Accuracy and Usage

**No rounding or clipping.** The calculation retains floating-point results. Round only when your analysis or reporting plan requires it. A percentage above 100 means the observed RMS amplitude exceeded the supplied reference; it does not by itself establish why.

**How to catch a reference mix-up.** As a check, an input equal to the reference should yield approximately 100. Pairing the waveform with another muscle’s reference can still produce a plausible-looking curve: its timing and shape will be preserved, but every nonzero percentage will be scaled incorrectly. Verify the participant, muscle, and units rather than relying on the plot alone.
