# Understanding the EMG Comb Band-Stop Filter

## A plain-language guide for non-engineers

> **What this document is about:** How `comb_band` reduces 60 Hz electrical interference and its harmonics in a full FIR-filtered facial muscle recording.

## 1. The Big Picture

An electrode can pick up both muscle activity and electrical interference from the environment. If a 60 Hz hum enters the recording, it can survive the first cleaning step because 60 Hz is inside the FIR filter’s 28–500 Hz passband. The comb filter addresses this specific problem.

A **notch** is a dip in the filter’s response: it reduces activity around a chosen frequency. A **comb** places several such dips at regular intervals. For this study, their centers are 60, 120, 180 Hz, and so on. These are called harmonics because they are whole-number multiples of 60 Hz. Their amplitudes do not have to be equal, and some may be absent.

**Where it fits:** Raw muscle voltage → FIR band-pass → **comb band-stop** → RMS → %MVC. Apply the comb to the full FIR output for **one muscle at a time**. Its output is still a signed voltage in millivolts (mV).

## 2. How the Code Flows (Quick Map)

| Step | What happens |
|---|---|
| Prepare | Copy one FIR-filtered channel and check its values and settings. |
| Locate the notches | List all positive multiples of 60 Hz strictly below half the sampling rate. |
| Apply each notch | Calculate its weights, initialize its memory, then filter once from beginning to end. |
| Return | Give the last stage’s waveform to the RMS step. The sample count and sampling rate are unchanged. |

## 3. Step-by-Step Explanation

### Step 1: Copy and check the recording

`filtered = data.copy()` creates a working array and leaves the input channel available for comparison. The code checks for a nonempty, one-dimensional array of finite values. One dimension means one channel in time order. It also checks that the sampling rate and Q are positive and finite, and that the base frequency is positive, finite, and below the Nyquist frequency. These checks catch invalid numbers; they cannot tell whether you selected the correct participant or muscle.

### Step 2: Find the “teeth” of the comb

```python
nyquist = sampling_rate / 2
frequencies = np.arange(base_hz, nyquist, base_hz)
```

At 2,000 samples per second, Nyquist is 1,000 Hz. The study therefore uses **16 notch centers: 60 through 960 Hz, spaced 60 Hz apart**. The list follows the AcqKnowledge option “all up to Nyquist.” It is based on the recording’s sampling rate, even though the earlier FIR has already reduced activity above 500 Hz. As an arithmetic example only, at 1,000 samples per second Nyquist would be 500 Hz, giving eight centers, 60 through 480 Hz.

### Step 3: Design one notch

```python
omega = 2 * np.pi * frequency / sampling_rate
alpha = np.sin(omega) / (2 * q)
cosine = np.cos(omega)
b = np.array([1.0, -2 * cosine, 1.0])
a = np.array([1 + alpha, -2 * cosine, 1 - alpha])
a0 = a[0]
b /= a0
a /= a0
```

**Where is the notch?** `omega` expresses its center in radians per sample: the amount a cycle advances between two measurements. The particular middle weight, `-2 * cosine`, places cancellation at that center; symmetry alone would not do that.

**How wide is it?** At a given center, higher Q makes the notch narrower; lower Q affects a wider neighborhood. Keep **Q = 5** for this protocol. The centers are equally spaced, but this does not mean each notch has the same width in Hz.

**What do the weights do?** The three `b` weights act on the current and two previous input samples. The feedback terms in `a` also use two previous outputs. Together these define a second-order filter, or *biquad*. Dividing both arrays by the original `a[0]` expresses the same filter with a leading denominator coefficient of one. It neither changes the intended gain nor makes an unstable filter stable.

### Step 4: Set the starting condition and filter forward

```python
zi = signal.lfilter_zi(b, a) * filtered[0]
filtered, _ = signal.lfilter(b, a, filtered, zi=zi)
```

The first sample has no recorded history. Each notch starts as though **its own input** had been constant at its first measured value. This is an assumption about the missing past. It avoids starting that stage from an arbitrary zero state; it cannot reconstruct what the muscle actually did before the recording began.

The pass runs forward once. It returns one value at each original sample index. Because a forward filter can change the phase of signal components, this does **not** guarantee that every waveform peak stays at exactly the same time.

### Step 5: Repeat in ascending order

The 60 Hz stage takes the FIR waveform; the 120 Hz stage takes the output of the 60 Hz stage; the 180 Hz stage takes the output of the 120 Hz stage, and so on. Each stage receives the previous stage’s **waveform**, not its final memory. If processing the same recording in chunks, each stage would need its own saved memory for the next chunk. The function shown processes one complete recording at a time.

## 4. A Concrete Analogy

Imagine an audio equalizer with sliders centered on 60, 120, and 180 Hz. Turning one down makes sounds near that pitch quieter, whether they came from a humming appliance or from a musical instrument. A notch works similarly: it responds to frequency, not the source. If both genuine muscle activity and interference contribute near 60 Hz, both can be reduced. The comb does not identify which part came from the muscle.

## 5. Glossary of Terms

| Term | Plain-English meaning |
|---|---|
| Fundamental / harmonic | The base frequency and its whole-number multiples. |
| Notch / comb | One dip in the frequency response / a series of regularly spaced dips. |
| Q | A setting that controls how selective each notch is around its center. |
| Nyquist frequency | Half the sampling rate; the upper boundary used to generate the list of centers. |
| Filter state | Internal memory summarizing earlier inputs and outputs needed for the next calculation. |
| Cascade | Several stages in sequence: each output waveform becomes the next input waveform. |
| Causal / forward | This comb stage uses present and earlier samples of its input. This describes the comb alone; the preceding centered FIR also uses later raw samples. |

## 6. Parameter Quick Reference

| Parameter | Study setting | Researcher check |
|---|---|---|
| `data` | Full FIR-filtered ZM or CS channel in mV | Do not feed in raw EMG, RMS, or a channel already comb-filtered. |
| `sampling_rate` | 2,000 Hz in the tested recordings | Read the channel’s actual rate rather than inferring it from the filename. |
| `base_hz` | 60 Hz | Use the recorded protocol. A 50 Hz series would be a different configuration. |
| `q` | 5 | Keep fixed when reproducing the study. |

## 7. Summary: One Sentence Each

1. Copy and validate the full FIR-filtered waveform for one muscle.
2. Place notch centers at the base frequency and its multiples below Nyquist.
3. Design each notch and initialize it using the first sample entering that stage.
4. Filter forward, passing the resulting waveform to the next notch.
5. Send the final comb waveform, still in mV, to the RMS function.

## 8. Notes on Accuracy and Usage

**Full-recording processing.** Pass the complete FIR-filtered ZM or CS waveform to `comb_band`. Each notch runs once from the first sample through the last. The function returns one filtered value per input sample on the original time grid.

**What was verified.** At the study settings, the reported comb comparisons agreed with AcqKnowledge to floating-point precision for Application ZM and CS, PsychoPy ZM and CS, and SlowRate ZM. Across those five comparisons the largest reported absolute comb error was approximately **2.17 × 10⁻¹⁴ mV**. This is numerical agreement on the tested data, not a claim that every stored bit is identical or that other settings have been validated.

**What still needs review.** A comb filter addresses interference near its chosen centers. It does not establish good electrode contact, identify participant movements, or recover muscle activity obscured by an artifact. Review the recording and journal before interpreting the resulting measurements.

**Technical references:** SciPy documentation for [lfilter](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.lfilter.html) and [lfilter_zi](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.lfilter_zi.html). The coefficient formulas above are those shown in the study’s `comb_band` function.
