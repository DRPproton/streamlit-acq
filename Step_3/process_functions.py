# Create by Dashel Ruiz Perez 
# 11/06/2026
# Process functions for the Stird Study. Replicating the ACQKNOWLEDGE processing steps.

import numpy as np
from scipy import signal


def fir_bandpass(data : np.ndarray, sampling_rate : float, fir_window: list =[0.44959, 0.49364, 0.05677, 0.0],
                low_hz: float = 28.0, high_hz: float = 500.0, num_taps : int = 285) -> np.ndarray:
    """
    Apply the FIR band-pass implementation. Replicating the ACQKNOWLEDGE processing steps for Stird Study.

    Args:
        data : numpy array
            The input data to be filtered.
        sampling_rate : float 
            The sampling rate of the input data.
        fir_window : list (optional) 
            The window coefficients for the FIR filter.
            Defaults to Blackman - 61 : Reference: AcqKnowledge 5 Software Guide page 720 .
        low_hz : float (optional) 
            The lower cutoff frequency for the band-pass filter. Defaults to 28.0 Hz.
        high_hz : float (optional)
            The upper cutoff frequency for the band-pass filter. Defaults to 500.0 Hz.
        num_taps : int (optional)
            The number of taps in the FIR filter. Defaults to 285.

    Returns:
        New floating-point numpy array. The filtered data.

    Raises:
        ValueError
            If the signal, sampling rate, cutoffs, tap count is invalid.
    Notes:
        The FIR stage uses an unscaled rectangular-window firwin design multiplied
        by the periodic Blackman − 61 dB window (sym=False). It repeats the endpoint
        values before convolution and uses valid mode to preserve the original
        sample count. The resulting coefficients are not symmetric, so the filter
        is not exactly zero-phase. No passband gain normalization is applied.

        At the tested protocol settings, the FIR → comb → RMS pipeline matched
        AcqKnowledge to floating-point precision across five muscle–recording
        combinations. In the separate comparison of the final RMS and %MVC
        channels for PsychoPy and SlowRate, all 7,773,566 paired values matched
        exactly after rounding both outputs to five decimal places. At eight
        decimal places, all RMS values matched, but 55 %MVC pairs differed by
        one unit in the last decimal place.

        Process the full recording before cropping. Retain full precision in the
        saved waveforms and apply any analysis rounding only after cleaning and
        %MVC normalization. Other filter settings require separate validation.
    """


    # Validate inputs.
    # Check that the input data is a one-dimensional array and not empty.
    if data.ndim != 1 or data.size == 0:
        raise ValueError("data must be a nonempty, one-dimensional array.")
    # Check that the input data is finite and does not contain NaN or infinite values.
    if not np.isfinite(data).all():
        raise ValueError("data contains NaN or infinite values.")
    # Check that the sampling rate is positive and finite.
    if not np.isfinite(sampling_rate) or sampling_rate <= 0:
        raise ValueError("sampling_rate must be positive and finite.")
    # Check that the cutoff frequencies are valid and within the Nyquist limit.
    if not 0 < low_hz < high_hz < sampling_rate / 2:
        raise ValueError("Cutoffs must satisfy: 0 < low_hz < high_hz < sampling_rate / 2.")
    # Check that the number of taps is a valid odd integer greater than or equal to 3.
    if (
        isinstance(num_taps, (bool, np.bool_))
        or not isinstance(num_taps, (int, np.integer))
        or num_taps < 3
        or num_taps % 2 == 0
    ):
        raise ValueError("num_taps must be an odd integer of at least 3.")

    # If the number of taps is not specified or is not 285, calculate it based on the sampling rate and low cutoff frequency.    
    if num_taps != 285 or num_taps is None:
        calculated_count = 4 * sampling_rate / low_hz
        num_taps = int(calculated_count)

        # Reproduce its adjustment to an odd number.
        if num_taps % 2 == 0:
            num_taps += 1

    # Design the base FIR without gain normalization.
    coefficients = signal.firwin(
        numtaps=num_taps,
        cutoff=[low_hz, high_hz],
        fs=sampling_rate,
        pass_zero=False,
        window="boxcar", # Use a rectangular window for the base FIR design.
        scale=False,
    )

    # Apply the custom window used in our comparison.
    window = signal.windows.general_cosine(
        num_taps,
        fir_window,
        sym=False,
    )
    # Multiply the FIR coefficients by the window to shape the filter response.
    coefficients *= window

    # Repeat endpoint values and center the filtered output.
    half_length = (num_taps - 1) // 2
    # Pad the data with edge values to handle the convolution at the boundaries.
    padded = np.pad(data, (half_length, half_length), mode="edge")

    # Perform the convolution using the designed FIR filter coefficients and return the valid part of the result to maintain the original signal length.
    return signal.convolve(padded, coefficients, mode="valid")



def comb_band(data: np.ndarray, sampling_rate: float, base_hz: float = 60.0, q: float = 5.0) -> np.ndarray:
    """
    Apply the validated cascade of RBJ notch filters to remove integer multiples of base_hz below Nyquist.
    Replicating the ACQKNOWLEDGE processing steps for <Lab> Study.
        
    Args:
        data : numpy array
            The input data to be filtered. Finite, nonempty 1D FIR-filtered signal.
        sampling_rate : float
            Positive finite sampling rate in Hz.
        base_hz : float
            Positive fundamental below Nyquist; defaults to 60 Hz.
        q : float
            Positive finite quality factor used for every notch; defaults to 5.
    
    Returns:
        numpy array
            New floating-point numpy array. The filtered data.
    
    Raises:
        ValueError
            If the input signal or parameters are invalid.
    
    Notes:
        The comb band-stop filter cascades one forward lfilter pass at each
        positive integer multiple of base_hz strictly below Nyquist, in ascending
        frequency order. At a sampling rate of 2,000 Hz and a base frequency of
        60 Hz, the cascade applies 16 notches from 60 through 960 Hz, each with
        Q = 5 at the tested protocol settings.

        Each notch initializes its filter state with lfilter_zi(b, a) multiplied
        by the first sample entering that stage. This models a constant input
        before the recording starts. The filter runs forward only and does not
        use zero initial conditions.

        The comb output matched AcqKnowledge to floating-point precision at the
        tested settings. Other settings require separate validation. Apply the
        comb filter to the full FIR-filtered recording before cropping so that
        the filter state carries through the eventual crop boundary.
    """
    filtered = data.copy()

    # Validate inputs.
    # Check that the input data is a one-dimensional array and not empty.
    if filtered.ndim != 1 or filtered.size == 0:
        raise ValueError("data must be a nonempty 1D array.")
    # Check that the input data is finite and does not contain NaN or infinite values.
    if not np.isfinite(filtered).all():
        raise ValueError("data contains NaN or infinite values.")
    # Check that the sampling rate is positive and finite.
    if not np.isfinite(sampling_rate) or sampling_rate <= 0:
        raise ValueError("sampling_rate must be positive and finite.")

    # Check that the base frequency is positive and below the Nyquist frequency.
    nyquist = sampling_rate / 2

    if not np.isfinite(base_hz) or not 0 < base_hz < nyquist:
        raise ValueError("base_hz must be positive and below Nyquist.")
    # Check that the quality factor is positive and finite.
    if not np.isfinite(q) or q <= 0:
        raise ValueError("q must be positive and finite.")

    # Generate the frequencies for the comb filter, which are integer multiples of base_hz below the Nyquist frequency.
    frequencies = np.arange(base_hz, nyquist, base_hz)

    # Apply the cascade of notch filters for each frequency in the generated list.
    for frequency in frequencies:
        # Calculate the normalized angular frequency and filter coefficients for the notch filter.
        omega = 2 * np.pi * frequency / sampling_rate
        alpha = np.sin(omega) / (2 * q)
        cosine = np.cos(omega)

        b = np.array([1.0, -2 * cosine, 1.0])
        a = np.array([1 + alpha, -2 * cosine, 1 - alpha])

        a0 = a[0]
        b /= a0
        a /= a0

        # Initialize the filter state using lfilter_zi and the first sample of the filtered signal to model a constant input before the recording starts.
        zi = signal.lfilter_zi(b, a) * filtered[0]
        # Apply the notch filter to the filtered signal using lfilter with the initialized state.
        filtered, _ = signal.lfilter(b, a, filtered, zi=zi)

    # After applying all the notch filters, return the final filtered signal.
    return filtered



def integration_moving_rms(data: np.ndarray, window_samples: int = 1000) -> np.ndarray:
    """Compute the trailing RMS.
        
        Args:
            data : numpy array
                Finite, nonempty 1D FIR-and-comb-filtered signal.
            window_samples : int
                Window length of at least two; defaults to 1000 (0.5 s at 2000 Hz).
        
        Returns:
            numpy array
                New nonnegative floating-point array with input length and units.
        
        Raises:
            ValueError
                If the signal or window length is invalid.
        
        Notes:
            Apply this function to the full comb-filtered waveform for one muscle at a
            time. The study uses a trailing window of 1,000 samples (0.5 seconds at
            2,000 Hz). Each output describes the signal magnitude over the window ending
            at that sample. It is nonnegative and has the same units as the input (mV).

            To reproduce the tested AcqKnowledge result, let k be the number of samples
            available in the window, including the current sample. Sum their squared
            values, divide by max(k - 1, 1), and take the square root. At the start of
            the recording, use only measured samples; no padding is added.

            The first output is abs(data[0]). The first full window ends at index 999:
            it includes samples 0 through 999 and uses a divisor of 999. Each subsequent
            window advances by one sample and keeps the same divisor.

            Conventional RMS divides by k. This implementation uses the divisor above
            to match AcqKnowledge at the study settings. It does not subtract the
            window mean, so the result is not a standard deviation.
        """
    # Create a copy of the input data to avoid modifying the original array.
    x = data.copy()

    # Validate inputs.
    # Check that the input data is a one-dimensional array and not empty.
    if x.ndim != 1 or x.size == 0:
        raise ValueError("data must be a nonempty 1D array.")
    # Check that the input data is finite and does not contain NaN or infinite values.
    if not np.isfinite(x).all():
        raise ValueError("data contains NaN or infinite values.")
    # Check that the window_samples parameter is a valid integer of at least 2.
    if (
        isinstance(window_samples, (bool, np.bool_))
        or not isinstance(window_samples, (int, np.integer))
        or window_samples < 2
    ):
        raise ValueError("window_samples must be an integer of at least 2.")

    # Compute the trailing RMS using a moving window approach.
    window_sums = np.convolve(x**2, np.ones(window_samples), mode="full",)[:x.size]

    # Compute the number of available samples for each position in the signal, ensuring that it does not exceed the specified window size. The denominator is calculated as the maximum of (available_samples - 1) and 1 to avoid division by zero.
    available_samples = np.minimum(np.arange(x.size) + 1, window_samples)

    # Calculate the denominator for the RMS calculation, ensuring that it is at least 1 to avoid division by zero.
    denominator = np.maximum(available_samples - 1, 1)

    # Return the square root of the average of the squared values over the moving window, which gives the RMS value for each sample in the signal.
    return np.sqrt(window_sums / denominator)



def express_as_percent_mvc(data: np.ndarray, mvc_value: float) -> np.ndarray:
    """
        Express each sample of a muscle's RMS waveform as a percentage of its maximum voluntary contraction (MVC) reference.
        Args:
            data : numpy array
                Finite, nonempty 1D FIR-and-comb-filtered-rms-integration signal.
                RMS values for one muscle, typically measured in millivolts (mV).
            mvc_value : float 
                Positive, finite MVC reference for the same participant and muscle, in the same units as `rms_signal`.

        Returns:
            numpy array: 
                A new floating-point array of %MVC values with the same length and sample order as the input.

        Raises:
            ValueError: 
                If the RMS waveform is empty, is not one-dimensional, or contains NaN or infinity; 
                or if the MVC reference is zero, negative, or nonfinite.

        Notes:
            This reproduces the AcqKnowledge waveform-math step: divide each RMS
            sample by (MVC / 100). For example, an RMS value of 0.025 mV with an
            MVC reference of 0.100 mV gives 25% MVC.

            The conversion changes only the vertical scale of the waveform. Values
            above 100% are retained: they indicate that the RMS amplitude at that
            sample exceeded the supplied MVC reference. No rounding is applied.
    """
            
    rms = data.copy()
    mvc = float(mvc_value)

    if rms.ndim != 1 or rms.size == 0 or not np.isfinite(rms).all():
        raise ValueError("data must be a nonempty, finite 1D array.")
    if not np.isfinite(mvc) or mvc <= 0:
        raise ValueError("mvc_value must be positive and finite.")

    return rms / (mvc / 100.0)

