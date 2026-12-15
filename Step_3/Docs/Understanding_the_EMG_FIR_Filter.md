# Understanding the EMG Signal Filter Function

## A plain-language guide for non-engineers

> **What this document is about:** How the study’s Python function, `fir_bandpass`, performs the first cleaning step on a facial muscle recording. You can follow the explanation without reading Python; the short code excerpts show where each step happens.

---

## 1. The Big Picture

Imagine turning down the bass on a recording to make a low rumble less noticeable. The control responds to **how fast the sound vibrates**, regardless of whether that sound came from the person speaking or from the room. A frequency filter works on the same principle.

Facial electromyography (**fEMG**) records electrical activity at the face. In this study, we process the zygomaticus major (**ZM**, in the cheek) and corrugator supercilii (**CS**, near the brow) separately. Each raw channel is a sequence of voltage measurements in millivolts (mV). A **frequency**, measured in hertz (Hz), tells us how many cycles per second a component of that voltage completes. It does not tell us how many times the participant smiled or frowned.

The function does two jobs:

1. **Design a band-pass filter.** Use 28 Hz and 500 Hz as the lower and upper cutoffs. Components well inside this band generally pass through; components outside it are reduced. The transition at each cutoff is gradual.
2. **Apply it to one full recording.** Combine neighboring measurements to give a new voltage for each original time point. The output is still a signed waveform in mV, with the same sample count and sampling rate.

**Where it fits in the study:** Raw mV → **FIR band-pass** → comb band-stop → root mean square (RMS) in mV → percentage of maximum voluntary contraction (%MVC). A useful distinction: 60 Hz lies **inside** the FIR passband. If electrical hum remains after the FIR step, that is expected. The comb filter targets that hum and its harmonics.

---

## 2. How the Code Flows (Quick Map)

| Step | What happens | What the code works on |
|---|---|---|
| 1. Design the recipe | Calculate 285 starting weights for the study’s frequency band. | Filter settings → base weights |
| 2. Shape the recipe | Multiply each weight by its matching window value. | Base weights → final weights |
| 3. Prepare the edges | Temporarily repeat the first and last measurements. | Raw muscle recording → padded recording |
| 4. Apply the recipe | Combine neighboring voltages using the final weights. | Padded recording + weights → filtered waveform |

Notice that the first two steps do not use the participant’s voltages. The same settings give the same weights for ZM and CS.

---

## 3. Step-by-Step Explanation

### Step 1: Designing the Filter — `signal.firwin`

```python
coefficients = signal.firwin(
    numtaps=num_taps,
    cutoff=[low_hz, high_hz],
    fs=sampling_rate,
    pass_zero=False,
    window="boxcar",
    scale=False,
)
```

#### What is a filter coefficient?

Think of a moving average: you take several neighboring measurements and combine them into one number. A finite impulse response (**FIR**) filter also combines a fixed number of neighbors, but it gives them different **weights**, called coefficients or taps. Some weights are positive and others negative. That allows a slowly changing component to largely cancel out while a faster component passes through.

#### What does each argument mean?

| Argument | Study value | What it does |
|---|---|---|
| `numtaps` | 285 | Uses 285 weights to calculate one filtered sample. This is the tap count recorded in AcqKnowledge. |
| `cutoff` | `[28.0, 500.0]` Hz | Sets the two edges of the band we want to retain. A cutoff is a transition, not an on/off switch. |
| `fs` | 2,000 Hz | Tells the designer how frequently the original voltage was sampled: once every 0.5 milliseconds. |
| `pass_zero` | `False` | Places zero frequency outside the passband. With these two cutoffs, the interval **between** them is the passband. |
| `window` | `"boxcar"` | Gives every base weight a window multiplier of one. The study-specific taper is applied in Step 2. |
| `scale` | `False` | Skips the usual adjustment that makes the filter’s gain exactly one at a reference frequency. No later gain normalization is applied. |

#### Does reducing zero frequency mean we corrected for baseline?

No. A constant voltage offset has a frequency of zero, so the filter strongly reduces it. An **experimental baseline** is a measurement taken during a chosen interval, such as a rest period. This function does not select a rest period, calculate its mean, or subtract it.

### Step 2: Shaping the Filter — the Custom Window

```python
window = signal.windows.general_cosine(
    num_taps,
    fir_window,
    sym=False,
)

coefficients *= window
```

#### What is a window, and why do we need one?

A perfectly sharp frequency boundary would require a filter extending indefinitely. We have 285 weights. The **window** tapers the outer weights so that small unwanted variations in the frequency response, called *ripples*, are reduced. The tradeoff is a more gradual transition between frequencies that pass and frequencies that are reduced.

#### What is `general_cosine`?

It creates the taper by combining cosine curves. The study uses the AcqKnowledge **Blackman −61 dB** window parameters: `[0.44959, 0.49364, 0.05677, 0.0]`. These four numbers describe the shape of the window. They generate **285 window values**, one for each filter coefficient. “−61 dB” identifies the window in the protocol; it does not mean the participant’s voltage is reduced by 61 dB throughout the recording.

#### What does `sym=False` mean?

SciPy offers two ways to sample the window shape: symmetric and periodic. Symmetric windows are common in FIR design, but this study uses the **periodic** version because it reproduced the AcqKnowledge reference in our comparisons. The recording itself is never repeated or wrapped around. Because this taper is not exactly mirror-symmetric, the final filter should not be described as exactly *zero-phase* (preserving the timing of every frequency component exactly).

#### What does `coefficients *= window` do?

It multiplies each base coefficient by the window value in the same position. For example, a base weight of 0.04 paired with a window value of 0.5 becomes 0.02. This step shapes the **filter weights**. It does not turn down the beginning or end of the participant’s recording.

### Step 3: Preparing the Data Edges — `np.pad`

```python
half_length = (num_taps - 1) // 2
padded = np.pad(data, (half_length, half_length), mode="edge")
```

#### Why does the filter need help at the edges?

At the study settings, each calculation uses 142 samples before the time point, the sample at that time point, and 142 samples after it. At the first time point there are no earlier measurements; at the last there are no later ones.

#### What does edge padding do?

It repeats the **first** measured value on the **left** and the **last** on the **right**. With a short example, `[2, 5, 9]` padded by two on each side becomes `[2, 2, 2, 5, 9, 9, 9]`. The study function pads by 142 on each side. These temporary values are an assumption about the boundaries, not new measurements. Repeating the endpoints matched the AcqKnowledge reference more closely than reflecting the signal or padding with zeros in our comparisons.

### Step 4: Applying the Filter — `signal.convolve`

```python
return signal.convolve(padded, coefficients, mode="valid")
```

#### What is convolution?

Convolution applies the finished weights across the padded recording. At each position it multiplies the neighboring voltages by their corresponding convolution weights and adds the products to produce one filtered voltage.

#### What does `mode="valid"` keep?

It keeps each position where all 285 weights fit over the **padded array**. Because we added 284 temporary samples in total, that produces exactly one output for every original sample. The first and last outputs are retained and use the repeated endpoint values. Each output keeps its original sample index; centered placement does not imply exact zero phase.

---

## 4. A Concrete Analogy

Imagine a sliding ruler with **285 marks** and a pointer in its center. Place the pointer on one time point of the recording. Each mark tells you what weight to give the voltage underneath it. Combine those weighted voltages, write the answer at the pointer, and slide the ruler forward by one sample.

**Example from the study:** Suppose the video cue occurs at 10.000 seconds. With 2,000 samples per second, the ruler reaches 71 milliseconds in each direction. The filtered voltage at the cue uses raw measurements from **9.929 through 10.071 seconds**.

This explains why we **process the full recording before cropping at the marker**. If we cut at the cue first, the measurements from 9.929 seconds up to the cue are no longer available. The function would repeat the first retained value instead, changing the calculation near the cut.

---

## 5. Glossary of Terms

| Term | Plain-English meaning |
|---|---|
| **Signal / sample** | The signal is the whole sequence of voltages. A sample is one voltage measured at one time. |
| **Frequency / sampling rate** | Frequency is how fast a signal component oscillates. Sampling rate is how often the instrument measures the signal. Both use Hz, but they describe different things. |
| **Band-pass / cutoff** | A band-pass filter retains a range of frequencies. The two cutoffs mark the transitions into and out of that range. |
| **Band-stop / notch** | A band-stop filter reduces a range of frequencies. A narrow band-stop is called a notch. The next study step uses multiple notches. |
| **FIR / tap / coefficient** | FIR means a finite set of input samples contributes to each output. A tap or coefficient is one of the weights. |
| **DC offset** | A constant component of the voltage. It is distinct from an experimental baseline. |
| **Window / taper** | A set of multipliers used to shape the filter coefficients. Here it is the periodic Blackman −61 dB window. |
| **Gain / ripple** | Gain describes how much of a frequency’s amplitude comes through. Ripple is a small variation in gain across frequencies. |
| **Convolution** | The weighted calculation that applies the filter to successive neighborhoods of samples. |
| **Edge padding / valid mode** | Padding temporarily repeats endpoint values. Valid mode keeps positions where the full filter fits over that extended array. |

---

## 6. Parameter Quick Reference

| Setting | Use for this study | What to watch for |
|---|---|---|
| Input channel | Full raw ZM or CS EMG100C channel, one muscle at a time | Supply a nonempty, one-dimensional NumPy array with finite samples. Do not apply the FIR again to an already filtered channel. |
| `sampling_rate` | Actual channel rate: 2,000 Hz in the tested recordings | The upper cutoff must be strictly below half the sampling rate (1,000 Hz here). |
| `low_hz`, `high_hz` | 28 Hz and 500 Hz | They define the band to retain. Changing either changes the protocol. |
| `num_taps` | Leave at 285 | In the current function, another valid odd integer triggers recalculation instead of being used directly. Passing `None` fails validation. |
| `fir_window`, `sym` | Blackman −61 dB parameters; `sym=False` | Use the tested periodic taper. Substituting a generic Blackman window or symmetric sampling changes the weights. |
| `scale`, padding, convolution | `False`, `"edge"`, `"valid"` | These are implementation settings. Together with the window and tap count, they describe the tested filter. |

---

## 7. Summary: One Sentence Each

1. **`signal.firwin`** designs the starting weights for a 28–500 Hz band-pass filter.
2. **`signal.windows.general_cosine`** creates the study’s 285 window values from four Blackman parameters.
3. **`coefficients *= window`** applies that taper to the weights before they touch the participant’s data.
4. **`np.pad(..., mode="edge")`** repeats each endpoint on its own side so the first and last time points can be filtered.
5. **`signal.convolve(..., mode="valid")`** returns one filtered voltage for every original time point, ready for the comb stage.

---

## 8. When to Trust This Filter — and When Not To

**What we checked.** At the study settings, the Python FIR, comb, and RMS outputs matched their corresponding AcqKnowledge reference channels to floating-point precision for five muscle–recording combinations: ZM and CS in Application, ZM and CS in PsychoPy, and ZM in SlowRate. That means the numerical differences were consistent with computer arithmetic. SlowRate CS had no separate stage-by-stage reference in that comparison.

**What that means for analysis.** In a separate comparison of the final RMS and %MVC channels from PsychoPy and SlowRate, all 7,773,566 paired values matched after rounding both outputs to five decimal places. At eight decimals, all RMS pairs matched; 55 %MVC pairs differed by 0.00000001 percentage points. Keep full precision when processing and saving. Round analysis or reporting values only when the analysis plan calls for it.

**What the test does not establish.** Matching AcqKnowledge verifies that Python reproduces the tested processing. It does not establish that every retained fluctuation came from the target muscle. Noise within the passband can remain. Review recording quality and journal notes, apply the later processing stages in order, and validate again before using different settings.

**References for the implementation:** AcqKnowledge 5 Software Guide, p. 334 (FIR settings) and p. 720 (window parameters); SciPy documentation for [firwin](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin.html), [general_cosine](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.windows.general_cosine.html), and [convolve](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.convolve.html); NumPy documentation for [pad](https://numpy.org/doc/stable/reference/generated/numpy.pad.html).

*Document version: 1.1 — lab guide for the validated facial EMG protocol.*
