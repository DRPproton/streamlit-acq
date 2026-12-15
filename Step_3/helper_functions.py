# Create by Dashel Ruiz Perez 
# 11/06/2026
# Helper functions for the Stird Study. Replicating the ACQKNOWLEDGE processing steps.

import bioread
import numpy as np
import pandas as pd
from pathlib import Path
import json
import h5py


def compare(actual, expected, sampling_rate):
    """Compare aligned Python output against an AcqKnowledge reference.
        
        Parameters
        ----------
        actual, expected : array_like
            Finite, nonempty 1D signals with identical shape, units and time origin.
            Pass Python output as actual and AcqKnowledge output as expected.
        sampling_rate : float
            Positive finite sample rate in Hz shared by the two signals.
        
        Returns
        -------
        pandas.Series
            Maximum absolute error, RMSE, relative RMSE in percent of expected
            signal RMS, signed mean error (actual - expected), and the first worst
            sample and its time in seconds. Relative RMSE is NaN for a zero-RMS
            reference. Sample/time positions are relative to the supplied arrays;
            add the slice offset when comparing an interior segment.
        
        Raises
        ------
        ValueError
            If signal shapes, values, or the sampling rate are invalid.
        
        Notes
        -----
        No alignment, resampling, scaling or rounding is performed. Tiny residuals
        are expected from floating-point arithmetic. pandas may display the sample
        index as a float because the Series also contains floating-point metrics.
        """
    actual = np.asarray(actual, dtype=float)
    expected = np.asarray(expected, dtype=float)

    if (
        actual.ndim != 1
        or expected.ndim != 1
        or actual.shape != expected.shape
        or actual.size == 0
    ):
        raise ValueError("Signals must be 1D with the same nonzero length.")

    if not (np.isfinite(actual).all() and np.isfinite(expected).all()):
        raise ValueError("Signals contain missing or infinite samples.")

    if not np.isfinite(sampling_rate) or sampling_rate <= 0:
        raise ValueError("sampling_rate must be positive and finite.")

    difference = actual - expected
    worst = int(np.argmax(np.abs(difference)))
    rmse = np.sqrt(np.mean(difference**2))
    reference_rms = np.sqrt(np.mean(expected**2))

    return pd.Series({
        "max_absolute_error": np.max(np.abs(difference)),
        "rmse": rmse,
        "relative_rmse_percent": (
            100 * rmse / reference_rms if reference_rms > 0 else np.nan
        ),
        "mean_error": np.mean(difference),
        "worst_sample": worst,
        "worst_time_seconds": worst / sampling_rate,
    })


def read_acq_files(files_suffix: dict[str, str | Path]) -> dict[str, bioread.Recording]:
    """Load AcqKnowledge (.acq) recordings and index them by task name.

    Args:
        files_suffix : (Mapping[str, str | Path])
            Mapping from task names (e.g., "APP", "PsychoPy", or "SlowRate") to their .acq file paths.

    Returns:
        dict[str, bioread.Recording]: 
            Maps each input task name to the recording returned by `bioread.read`. 
            An empty input mapping returns an empty dictionary.

    Raises:
        OSError: 
            If `bioread.read` raises an OSError for any file. 
            The function prints the affected path and stops without returning partial results.

    Example:
        >>> from pathlib import Path
        >>> folder = Path("data")
        >>> study_id = "1111"
        >>> files_suffix = {
        ...     "APP": folder / f"{study_id}_fEMG_div_2APP_raw.acq",
        ...     "PsychoPy": folder / f"{study_id}_fEMG_div_3PsychoPy_raw.acq",
        ...     "SlowRate": folder / f"{study_id}_fEMG_div_4SlowRate_raw.acq",
        ... }
        >>> recordings = read_acq_files(files_suffix)
        >>> psychopy_recording = recordings["PsychoPy"]
    """
    # Validate input type
    if not isinstance(files_suffix, dict):
        raise ValueError("files_suffix must be a dictionary mapping task names to file paths.")

    # Validate that all keys are strings and all values are strings or Path objects
    for task, path in files_suffix.items():
        if not isinstance(task, str):
            raise ValueError(f"Task name must be a string, got {type(task).__name__} for task '{task}'.")
        if not isinstance(path, (str, Path)):
            raise ValueError(f"File path must be a string or Path object, got {type(path).__name__} for task '{task}'.")

    # Read each file and store the recordings in a dictionary
    acq_data = {}
    # Use a try-except block to catch OSError and provide a clear error message
    for task, path in files_suffix.items():
        try:
            # Read the .acq file
            acq_data[task] = bioread.read(path)
        except OSError as e:
            # Print the error message and raise a new OSError with a user-friendly message
            print(f"Error {e} Could not open/read file: {path}")
            raise OSError("Please check source folder and try again!")
    # Return the dictionary of recordings
    return acq_data


def show_channels(data: dict[str, bioread.Recording]) -> pd.DataFrame:
    """Return a table of channel information for each task in the data dictionary.

        Args:
            data : dict[str, bioread.Recording]
                Dictionary of task names mapped to loaded bioread recordings. 
                From read_acq_files function.

        Returns:
            pandas : DataFrame
                One row per channel with task, index, order_num, name, units, 
                rate_hz and samples.index is the zero-based position in recording.channels; 
                order_num is the source channel identifier.
                If there are no channels, the returned table has no columns.
    """
    # Validate input type
    if not isinstance(data, dict):
        raise ValueError("data must be a dictionary of task names to bioread recordings.")

    # Validate that all values in the dictionary are bioread.Recording instances
    for task, recording in data.items():
        if not isinstance(recording, bioread.Recording):
            raise ValueError(f"Value for task '{task}' is not a bioread.Recording instance.")

    # Build a list of channel information dictionaries
    channel_rows = []
    try:
        # Iterate through each task and its corresponding recording
        for task, recording in data.items():
            # Iterate through each channel in the recording and collect its information
            for index, channel in enumerate(recording.channels):
                # Append a dictionary with channel details to the list
                channel_rows.append({"task": task, "index": index, "order_num": channel.order_num,
                                    "name": channel.name, "units": channel.units,
                                    "rate_hz": channel.samples_per_second, "samples": len(channel.data)})
    # Catch any unexpected exceptions and raise a ValueError with a descriptive message
    except Exception as e:
        raise ValueError(f"Error occurred while processing channel information: {e}")
    
    # Return a DataFrame constructed from the list of channel information dictionaries
    return pd.DataFrame(channel_rows)


def choose_indexes_per_file(data_df: pd.DataFrame, file_name: str) -> dict[str, int]:
    """Map exact channel names to zero-based indices for one task.
    
        Args:
            data_df : pandas.DataFrame
                Channel inventory containing task, index and name columns.
            file_name : str
                Task key, such as APP, PsychoPy or SlowRate, not a filesystem path.

        Returns:
            dict
                Channel names mapped to their indices. A task without rows returns
                an empty dictionary. Duplicate names retain the last matching index.

        Notes:
            Confirm names are unique before using this lookup. This function does
            not validate duplicates or the resulting mapping against a recording.
    """

    # Validate input types and required columns
    if not isinstance(data_df, pd.DataFrame):
        raise ValueError("data_df must be a pandas DataFrame.")
    # Validate that the required columns are present in the DataFrame
    if "task" not in data_df.columns or "index" not in data_df.columns or "name" not in data_df.columns:
        raise ValueError("data_df must contain 'task', 'index', and 'name' columns.")
    # Validate that file_name is a string
    if not isinstance(file_name, str):
        raise ValueError("file_name must be a string.")
    # Filter the DataFrame for the specified task and select relevant columns
    try:
        subset = data_df.loc[data_df["task"] == file_name, ["task", "index", "name"]]
    except Exception as e:
        raise ValueError(f"Error occurred while filtering data: {e}")

    # Return a dictionary mapping channel names to their indices, handling duplicates by keeping the last occurrence
    return dict(zip(subset["name"], subset["index"]))


def save_processed_emg_h5(output_path: str | Path, *, recording: bioread.Recording, 
                        source_path: str | Path, sampling_rate: float | int,
                        zm_rms: np.ndarray, zm_percent: np.ndarray, cs_rms: np.ndarray, 
                        cs_percent: np.ndarray, zm_mvc: np.ndarray, cs_mvc: np.ndarray):
    """Save four processed facial EMG channels and source metadata to a new HDF5 file.
        The four waveforms must be finite, nonempty, one-dimensional arrays of equal
        length. Supply full waveforms aligned to the start of the source recording:
        the file uses a time origin of 0 seconds and preserves event markers on the
        original recording clock. The function checks that the four lengths match,
        but does not verify their alignment against the source recording.
    Args:
        output_path (str | Path): 
            Destination HDF5 path. Missing parent directories are created. An existing file is never overwritten.
        recording: bioread.Recording
            Full recording object returned by `bioread.read`, used to retrieve the original sampling rate, journal, and event markers.
            Pass the recording itself, not an individual channel.
        source_path (str | Path): 
            Path to the original AcqKnowledge file. Only the filename is stored; the source file is not reopened.
        sampling_rate: float
            Positive, finite sampling rate of the four processed waveforms, in Hz.
        zm_rms : numpy array 
            Zygomaticus major (ZM) RMS waveform, in mV.
        zm_percent : numpy array 
            ZM waveform already expressed as %MVC.
        cs_rms : numpy array 
            Corrugator supercilii (CS) RMS waveform, in mV.
        cs_percent : numpy array 
            CS waveform already expressed as %MVC.
        zm_mvc : numpy array 
            Positive, finite ZM reference used for the %MVC conversion, in mV.
        cs_mvc : numpy array  
            Positive, finite CS reference used for the %MVC conversion, in mV.

    Returns:
        pathlib.Path: 
            Path to the HDF5 file written.

    Raises:
        ValueError: 
            If the sampling rate or either MVC reference is nonfinite
            or nonpositive; a waveform is empty, nonfinite, or not 1D; the
            waveform lengths differ; or metadata contains nonfinite JSON numbers.
        TypeError: 
            If source metadata contains a value that cannot be
            serialized to JSON.
        AttributeError: 
            If `recording` or an event marker lacks a required attribute.
        FileExistsError: 
            If `output_path` already exists.
        OSError: 
            If the destination directory or file cannot be created or the file cannot be written.

    Notes:
        The `signals` group stores the channels in this order: `ZM mv`, `ZM %`,
        `CS mv`, `CS %`. The `channel_order` dataset records that order. Each
        signal dataset includes its label, units, and sampling rate.

        `metadata/source` stores the source filename, base sampling rate,
        journal as supplied by bioread, and event markers with their text,
        original time and sample indices, type code, and channel number.
        `metadata/processing` stores the two MVC references in mV. Both
        metadata datasets contain JSON text.

        This function saves the supplied waveforms without filtering, rounding,
        or recalculating %MVC. Raw source channels are not included.
    """
    # Convert paths and sampling rate to appropriate types
    output_path = Path(output_path)
    sampling_rate = float(sampling_rate)

    # Validate inputs
    # Check that sampling_rate is positive and finite
    if not np.isfinite(sampling_rate) or sampling_rate <= 0:
        raise ValueError("sampling_rate must be positive and finite.")

    # Check that MVC values are positive and finite
    mvc = {"ZM": float(zm_mvc), "CS": float(cs_mvc)}
    if any(not np.isfinite(value) or value <= 0 for value in mvc.values()):
        raise ValueError("Both MVC values must be positive and finite.")

    # Convert waveforms to numpy arrays and validate them
    signals = {
        "ZM mv": (np.asarray(zm_rms, dtype=float), "mV"),
        "ZM %": (np.asarray(zm_percent, dtype=float), "% MVC"),
        "CS mv": (np.asarray(cs_rms, dtype=float), "mV"),
        "CS %": (np.asarray(cs_percent, dtype=float), "% MVC"),
    }

    # Validate that each signal is a nonempty 1D array and contains only finite values
    for label, (values, _) in signals.items():
        if values.ndim != 1 or values.size == 0:
            raise ValueError(f"{label} must be a nonempty 1D array.")
        if not np.isfinite(values).all():
            raise ValueError(f"{label} contains NaN or infinity.")

    # Check that all four signals have the same length
    lengths = {values.size for values, _ in signals.values()}
    if len(lengths) != 1:
        raise ValueError("All four channels must have the same sample count.")

    # Preserve event times on the original recording clock.
    source_metadata = {
        "filename": Path(source_path).name,
        "base_sampling_rate_hz": float(recording.samples_per_second),
        "journal": recording.journal,
        "event_markers": [
            {
                "text": marker.text,
                "time_index": float(marker.time_index),  # Seconds
                "sample_index": int(marker.sample_index),  # Source sample grid
                "type_code": marker.type_code,
                "channel_number": marker.channel_number,
            }
            for marker in (recording.event_markers or [])
        ],
    }

    # Store the MVC references in mV for later processing.
    processing_metadata = {"mvc_mV": mvc}

    # Serialize before creating the file.
    source_json = json.dumps(source_metadata, ensure_ascii=False, allow_nan=False)
    processing_json = json.dumps(processing_metadata, allow_nan=False)
    text_dtype = h5py.string_dtype(encoding="utf-8")

    # Create parent directories if they don't exist.
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # "x" creates a new file and refuses to overwrite an existing one.
    with h5py.File(output_path, "x") as h5:
        h5.attrs.update(
            format="processed-facial-emg",
            schema_version=1,
            sampling_rate_hz=sampling_rate,
            sample_count=lengths.pop(),
            time_origin_seconds=0.0,
        )
        # Store the order of the channels in the HDF5 file.
        h5.create_dataset("channel_order", data=list(signals), dtype=text_dtype)
        group = h5.create_group("signals", track_order=True)

        # Store each signal in its own dataset with compression, shuffling, and checksum.   
        for label, (values, units) in signals.items():
            dataset = group.create_dataset(
                label,
                data=values,
                compression="gzip",
                shuffle=True,
                fletcher32=True,
            )
            dataset.attrs.update(
                label=label,
                units=units,
                sampling_rate_hz=sampling_rate,
            )
        # Store the source and processing metadata as JSON text in a separate group.
        metadata = h5.create_group("metadata")
        metadata.create_dataset("source", data=source_json, dtype=text_dtype)
        metadata.create_dataset("processing", data=processing_json, dtype=text_dtype)
    # Return the path to the newly created HDF5 file.
    return output_path



def get_reference_channels(data, taks, app_idx, muscle_name):
    data = data[taks]
    raw_index = app_idx[f"{muscle_name} - EMG100C"]
    reference_indices_fir = app_idx[f"{muscle_name} - FIR"]
    reference_indices_comb = app_idx[f"{muscle_name} - Comb"]
    if muscle_name == "ZM":
        try:
            reference_indices_integrate = app_idx[f"{muscle_name} - Int"]
        except KeyError:
            reference_indices_integrate = app_idx[f"{muscle_name} - Integrate"]
    else:
        reference_indices_integrate = app_idx[f"{muscle_name} - Integrate"]

    raw_channel = data.channels[raw_index]
    reference_channel_fir = data.channels[reference_indices_fir]
    reference_channel_comb = data.channels[reference_indices_comb]
    reference_channel_integrate = data.channels[reference_indices_integrate]

    return raw_channel, reference_channel_fir, reference_channel_comb, reference_channel_integrate



def get_channel_idx(data: dict, taks: str, app_idx: dict, muscle_name: str):
    try:
        data = data[taks]
        raw_index = app_idx[f"{muscle_name} - EMG100C"]
        raw_channel = data.channels[raw_index]
    except KeyError as e:
        raise KeyError(f"Channel for {muscle_name} not found in task {taks}: {e}")
    return raw_channel