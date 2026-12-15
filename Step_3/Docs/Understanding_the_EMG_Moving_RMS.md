# Understanding the EMG Moving RMS Function

## A plain-language guide for non-engineers

> **What this document is about:** How `integration_moving_rms` turns a facial muscle’s filtered voltage into a waveform showing how large that voltage has been over the most recent half-second. This guide describes the calculation that matched the study’s AcqKnowledge **Transform → Integrate → Root Mean Square** output.

## 1. The Big Picture

Suppose two successive measurements are +0.03 and −0.03 millivolts (mV). Their ordinary average is zero, even though both measurements are clearly different from zero. A researcher interested in the **magnitude** of the electrical activity needs a way to count both swings. Squaring the voltages makes both contributions positive. Taking a square root at the end brings the answer back to mV.

**Where it fits:** Raw voltage → FIR band-pass → comb band-stop → **moving RMS in mV** → percentage of maximum voluntary contraction (%MVC). Run this function separately on the full comb-filtered ZM or CS waveform. Its output is a running measure of electrical amplitude. It does not measure muscle force or express activity as a percentage.

## 2. How the Code Flows (Quick Map)

| Step | What happens |
|---|---|
| Prepare | Copy the channel and validate the data and window length. |
| Look backward | At each time point, take the current voltage and up to 999 earlier voltages. |
| Combine | Square each voltage and add the squares within this window. |
| Scale | Divide by the number of available samples minus one, using a minimum divisor of one. |
| Return | Take the square root. Each input sample has one nonnegative output at the same index. |

## 3. Step-by-Step Explanation

### Step 1: Copy and check one muscle channel

`x = data.copy()` makes a working copy. The function expects a nonempty, one-dimensional NumPy array and rejects missing or infinite values. The window must be an integer of at least two; a Boolean such as `True` is rejected. Use the **real, floating-point voltage array from the comb stage**. The copy retains its input type: if integer counts are supplied instead, large values can overflow when squared.

### Step 2: Add the squared voltages in each trailing window

```python
window_sums = np.convolve(x**2, np.ones(window_samples), mode="full")[:x.size]
```

`x**2` squares each voltage. The ones give every squared voltage in the window equal weight. Convolution here just calculates a running sum: as the window advances, the newest square enters and, once the window is full, the oldest square drops out.

The slice `[:x.size]` keeps one sum for each recorded time point. The extra convolution results that would occur **after** the last measured sample are discarded. At the beginning, only recorded samples contribute: no reflected, repeated, or invented samples are counted.

### Step 3: Count what is actually available

```python
available_samples = np.minimum(np.arange(x.size) + 1, window_samples)
denominator = np.maximum(available_samples - 1, 1)
```

Call the available count **k**. At the first sample, k is 1. At the second it is 2. It grows until the window is full and then stays at 1,000. The divisor is **max(k − 1, 1)**. The minimum of one prevents division by zero at the first sample.

| Output index (counting from 0) | Input indices included | Count | Divisor |
|---:|---|---:|---:|
| 0 | 0 only | 1 | 1 |
| 1 | 0–1 | 2 | 1 |
| 2 | 0–2 | 3 | 2 |
| 998 | 0–998 | 999 | 998 |
| 999 | 0–999 | 1,000 | 999 |
| 1,000 | 1–1,000 | 1,000 | 999 |

### Step 4: Take the square root

```python
return np.sqrt(window_sums / denominator)
```

Squaring changes mV to mV²; taking the square root restores mV. At index 0 this gives exactly the magnitude of the first sample: if the first voltage is −0.03 mV, the first output is 0.03 mV. There is no wait for a full window and no subtraction of the window mean or a resting baseline.

## 4. A Concrete Example

Imagine a **three-sample window** and four recorded voltages: +3, −4, 0, and +6, in arbitrary voltage units. These numbers make the arithmetic easy to follow; the lab uses a 1,000-sample window.

| Current sample | Voltages in its window | Sum of squares | Divisor | Output |
|---|---|---:|---:|---:|
| +3 | +3 | 9 | 1 | 3.00 |
| −4 | +3, −4 | 25 | 1 | 5.00 |
| 0 | +3, −4, 0 | 25 | 2 | 3.54 |
| +6 | −4, 0, +6 | 52 | 2 | 5.10 |

Two details explain what you might see in a plot. At the **second** sample, the output can exceed either individual magnitude because two squared values are divided by one. At the **third** sample, the instantaneous voltage is zero but the output is still positive: the window remembers earlier activity.

## 5. Glossary of Terms

| Term | Plain-English meaning |
|---|---|
| Sample | One voltage measured at one time point. |
| Trailing window | A group ending at the current sample and extending backward. It includes no future samples of the comb waveform. |
| Moving RMS waveform | A series of local magnitude estimates, one for each input sample. In this guide, “RMS” refers to the tested AcqKnowledge calculation. |
| Divisor | The number used to scale the sum of squares before taking the square root. |
| %MVC | A later conversion that expresses the RMS voltage relative to a muscle-specific reference. |

## 6. Parameter Quick Reference

| Parameter | Study value | What to check |
|---|---|---|
| `data` | One full FIR- and comb-filtered muscle channel in mV | Use ZM or CS, not both in one array. |
| `window_samples` | 1,000 samples | The setting is a count, not milliseconds. If the recording is shorter, the function uses the available samples throughout. |
| Sampling rate | 2,000 samples/second in the tested recordings | It is not an argument to this function. It determines what the window means in time: 1,000 ÷ 2,000 = 0.5 seconds. |

## 7. Summary: One Sentence Each

1. Start with the signed comb-filtered voltage for one muscle.
2. Square and sum the samples in a window ending at the current time point.
3. Divide the sum by **max(k − 1, 1)**, where k is the number of measured samples in that window.
4. Take the square root to get a nonnegative magnitude in mV.
5. Keep the full-length waveform for the separate %MVC calculation.

## 8. Notes on Accuracy and Usage

**Why not use a standard RMS shortcut?** Conventional RMS divides the sum of squares by k. The study implementation divides by k − 1 when k is greater than one because that reproduced the AcqKnowledge reference. For a full 1,000-sample window, this gives a value about **0.05% higher** than conventional RMS for a nonzero window. The difference can be much larger during startup. This is also different from standard deviation, which subtracts the mean before squaring.

**How to read the timing.** A voltage burst contributes to the RMS estimate as soon as it arrives and continues contributing until it leaves the trailing window. A high RMS value at one time point therefore describes recent electrical activity, rather than the voltage at that instant. Even though this RMS step only looks backward, the earlier FIR step uses samples on both sides of each time point.

**What the lab verified.** In the five reported RMS comparisons (Application ZM and CS, PsychoPy ZM and CS, and SlowRate ZM), the largest absolute difference from the AcqKnowledge RMS reference was approximately **2.94 × 10⁻¹⁵ mV**. That is agreement to floating-point precision for the tested recordings and settings. It does not require rounding the waveform or changing the divisor.
