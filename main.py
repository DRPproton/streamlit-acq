# Dashel Ruiz Perez 11/2026
import pandas as pd
# ============================================================
# 0. IMPORTS
import streamlit as st
from pathlib import Path
from helpers import *
import time
import sys
from importlib.metadata import version
# TEST SUPPORT: Remove this import if removing the Load test data button.
from test_data import load_test_recording, TEST_FILE
from journal_text_extraction import extract_journal_text_bs4

# ============================================================
# 1. APPLICATION CONFIGURATION
# ============================================================

MUSCLES = ["ZM", "CS"]

# The first two MVC steps follow their respective baselines.
MVC_STEPS = [
    ("ZM", "SMILE2"),
    ("CS", "Furrow2"),
    ("ZM", "EyesWide1"),
    ("CS", "Kiss1"),
]

OUTPUT_FOLDER = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_FOLDER / "result.csv"


# ============================================================
# 2. SMALL HELPER FUNCTIONS FOR THIS STREAMLIT PAGE
# ============================================================

def advance_step():
    st.session_state.current_step += 1
    index = st.session_state.current_step
    if index >= len(MVC_STEPS):
        st.session_state.stage = "review"
    elif index < len(MUSCLES):
        st.session_state.stage = "baseline"
    else:
        st.session_state.stage = "max_window"
    st.rerun()


# ============================================================
# 3. SESSION STATE
# ============================================================
#
# Streamlit reruns this whole file from top to bottom after almost
# every user interaction.
#
# Session State remembers where we are between those reruns.
# ============================================================


if "acq_data" not in st.session_state:
    st.session_state.acq_data = None

if "file_signature" not in st.session_state:
    st.session_state.file_signature = None

if "current_step" not in st.session_state:
    st.session_state.current_step = 0

if "stage" not in st.session_state:
    st.session_state.stage = "upload"

if "results" not in st.session_state:
    st.session_state.results = {}

if "study_id" not in st.session_state:
    st.session_state.study_id = ""

if "cal_error" not in st.session_state:
    st.session_state.cal_error = None

if "needs_manual_review" not in st.session_state:
    st.session_state.needs_manual_review = False

# TEST SUPPORT: Real ACQ uploads work with this enabled; nothing needs disabling.
# To remove test support entirely, remove all TEST SUPPORT blocks together.
# Keep the fixed CSV_PATH = OUTPUT_FOLDER / "result.csv" near the top.
if "is_test_data" not in st.session_state:
    st.session_state.is_test_data = False

if st.session_state.is_test_data:
    CSV_PATH = OUTPUT_FOLDER / "test_results.csv"
else:
    CSV_PATH = OUTPUT_FOLDER / "result.csv"

# ============================================================
# 4. PAGE HEADER
# ============================================================

title_column, file_column = st.columns([3, 2])

with title_column:
    st.title("Baseline acq extractor")

with file_column:
    if st.session_state.acq_data is not None:
        st.caption("Current recording")

        file_name = st.session_state.file_signature[0]
        st.write(file_name)

        channel_count = len(st.session_state.acq_data.channels)
        st.caption(f"Channels: {channel_count}")

st.divider()

# TEST SUPPORT: Remove this message block if removing synthetic-data support.
# It stays hidden automatically when a real ACQ file is loaded.
if st.session_state.is_test_data:
    st.info("Synthetic test recording — results save to test_results.csv.")

# ============================================================
# 5. FILE UPLOAD
# ============================================================

if st.session_state.stage == "upload":

    # TEST SUPPORT: To hide synthetic loading, comment out this entire button block.
    # Keep the state initialization above unless removing all test support together.
    if st.button("Load test data"):
        st.session_state.acq_data = load_test_recording()

        st.session_state.file_signature = (
            TEST_FILE.name,
            TEST_FILE.stat().st_size,
            "synthetic",
        )

        st.session_state.study_id = "1000"
        st.session_state.is_test_data = True
        st.session_state.current_step = 0
        st.session_state.results = {}
        st.session_state.needs_manual_review = False
        st.session_state.cal_error = None

        for _, marker_name in MVC_STEPS:
            st.session_state.pop(f"adjust_max_window_{marker_name}", None)
            st.session_state.pop(f"shift_{marker_name}", None)

        if st.session_state.is_test_data:
            st.info(
                "Synthetic test recording — results save to test_results.csv."
            )

        st.session_state.stage = "overview"
        st.rerun()

    # ==========================================================================

    uploaded_file = st.file_uploader('Choose a *.acq file', type=['acq'])

    if uploaded_file is None:
        st.info("Please upload a *.acq file")
        st.stop()

    if uploaded_file is not None:
        file_signature = (uploaded_file.name, uploaded_file.size, uploaded_file.type)

        if st.session_state.file_signature != file_signature:
            try:
                acq_data = load_acq_file(uploaded_file)
            except Exception as error:
                st.error(
                    "bioread could not open this recording. "
                    "This does not necessarily mean your .acq file is invalid."
                )
                # Keep the actual reader error visible for diagnosing this file.
                st.code(f"{type(error).__name__}: {error}", language="text")
                with st.expander("Reader details"):
                    st.text(f"bioread: {version('bioread')}")
                    st.text(f"Python: {sys.version.split()[0]}")
                    st.text(f"Python executable: {sys.executable}")
                    st.text(f"Uploaded size: {uploaded_file.size:,} bytes")
                st.stop()

            st.session_state.acq_data = acq_data
            st.session_state.file_signature = file_signature
            # TEST SUPPORT: Keep while the test button exists; real uploads use result.csv.
            # Remove this assignment only when removing synthetic-data support entirely.
            st.session_state.is_test_data = False

            # Extract ID
            study_id = extract_study_id(uploaded_file.name)
            st.session_state.study_id = study_id
            st.session_state.study_id_input = study_id
            st.session_state.stage = "overview"
            st.rerun()

acq_data = st.session_state.acq_data

# ============================================================
# 6. FILE INFORMATION
# ============================================================

if st.session_state.stage == "overview":

    file_info_column, journal_column = st.columns(2)
    if acq_data is not None:
        with file_info_column:
            st.subheader("File information")
            st.write(f"File name: {st.session_state.file_signature[0]}")
            st.write(f"Number of channels: {len(acq_data.channels)}")
            channel_list = ["- " + channel.name for channel in acq_data.channels]
            st.markdown("\n".join(channel_list))
        try:
            if acq_data.journal:
                with journal_column:
                    st.subheader("Journal Information")
                    # Example usage - replace with actual journal text extraction logic
                    journal_text = extract_journal_text_bs4(acq_data.journal)
                    st.text_area("Journal Text", value=journal_text, height=300)
        except Exception as e:
            with journal_column:
                st.write("No Journal Information")

    st.divider()

    # ============================================================
    # 7. OVERVIEW / START
    # ============================================================
    st.info(
        "File loaded successfully. Start the analysis when you are ready."
    )

    if st.button("Start Calculation"):
        st.session_state.stage = "baseline"
        st.rerun()
    st.stop()

# ============================================================
# 8. DETERMINE THE CURRENT MUSCLE
# ============================================================
#
# THIS REPLACES:
#
#     for muscle in muscles:
#
# Only ONE muscle is active at a time.
# ============================================================

if st.session_state.stage == "baseline":
    muscle_index = st.session_state.current_step

    if muscle_index >= len(MUSCLES):
        st.session_state.stage = "review"
        st.rerun()

    muscle = MUSCLES[muscle_index]

    selected_channel = find_muscle_channel(acq_data, muscle)

    if selected_channel is None or len(selected_channel.data) == 0:
        st.error(f"Could not find RMS channel for {muscle}")
        time.sleep(3)
        st.session_state.needs_manual_review = True
        advance_step()

    # Create the result container for this muscle if needed.
    if muscle not in st.session_state.results:
        st.session_state.results[muscle] = {}

    st.subheader(
        f"Muscle {muscle_index + 1}/{len(MUSCLES)}: {muscle}"
    )

    # ============================================================
    # 9. BASELINE STEP
    # ============================================================
    #
    # Desired behavior:
    #
    #   1. Show the FULL signal.
    #   2. Calculate the baseline automatically ONCE.
    #   3. Show the baseline number.
    #   4. User visually checks the full graph.
    #   5. User presses Continue.
    #
    # There is NO baseline adjustment/recalculation form.
    # ============================================================

    st.write("### Full signal")
    # Show the entire signal
    fig = plot_channel(selected_channel)

    st.plotly_chart(fig, width="stretch")

    if "baseline" not in st.session_state.results[muscle]:

        try:
            baseline = calculate_baseline(selected_channel, acq_data)
        except ValueError as exc:
            st.error(str(exc))
            time.sleep(3)
            st.session_state.needs_manual_review = True
            st.session_state.stage = "max_window"
            st.rerun()

        if baseline is None or not np.isfinite(baseline["value"]):
            st.error(f"Could not calculate baseline for muscle {muscle}")
            time.sleep(3)
            st.session_state.needs_manual_review = True
            st.session_state.stage = "max_window"
            st.rerun()

        st.session_state.results[muscle]["baseline"] = baseline

    baseline = (st.session_state.results[muscle]["baseline"])

    st.write(f"**{muscle} baseline:** {baseline['value']:.4f}")

    st.caption(f"Selected baseline interval: {baseline['start']:.2f} to {baseline['end']:.2f} seconds")

    st.info("Check the full signal above. If the baseline result looks reasonable, continue to the max step.")

    continue_calculations, skip_baseline = st.columns(2)

    with continue_calculations:
        if st.button("Continue to max", key=f"continue_baseline_{muscle}"):
            st.session_state.stage = "max_window"
            st.rerun()

    with skip_baseline:
        if st.button("Skip baseline and flag for manual review"):
            st.session_state.results[muscle].pop("baseline", None)
            st.session_state.needs_manual_review = True
            st.session_state.stage = "max_window"
            st.rerun()
    st.stop()

# Review each MVC independently, including when an earlier marker was missing.
if st.session_state.stage == "max_window":
    index = st.session_state.current_step
    muscle, marker_name = MVC_STEPS[index]
    selected_channel = find_muscle_channel(acq_data, muscle)
    if selected_channel is None or len(selected_channel.data) == 0:
        st.session_state.needs_manual_review = True
        advance_step()

    if index < len(MUSCLES):
        marker_time = time_by_marker(acq_data, marker_name)
        missing_message = f"Could not find {marker_name}."
    else:
        cutoff = time_by_marker(acq_data, "FURROW1")
        marker_time = None if cutoff is None else time_by_marker(
            acq_data, marker_name, last_after=cutoff
        )
        missing_message = f"No verified {marker_name} after FURROW1."

    if marker_time is None:
        st.warning(f"{missing_message} Skipping {muscle} MVC ({marker_name}).")
        st.session_state.needs_manual_review = True
        time.sleep(2)
        advance_step()

    st.write(f"### Max window for {muscle} (marker: {marker_name})")
    st.write(f"Marker time: **{marker_time:.2f} seconds**")
    adjust_key = f"adjust_max_window_{marker_name}"
    adjusting = st.session_state.get(adjust_key, False)
    shift = 2.0
    if adjusting:
        shift = st.number_input(
            "Seconds before and after the marker",
            min_value=0.5, max_value=20.0, value=2.0, step=0.5,
            key=f"shift_{marker_name}",
        )

    start_time = marker_time - shift
    end_time = marker_time + shift
    fs = selected_channel.samples_per_second
    max_fig = plot_channel(
        selected_channel, marker_time=marker_time, marker_name=marker_name,
        start_time=start_time, end_time=end_time,
    )
    st.plotly_chart(max_fig, width="stretch")
    st.caption(f"Selected window: {start_time:.2f} to {end_time:.2f} seconds")
    complete = 0 <= start_time < end_time <= len(selected_channel.data) / fs
    if not complete:
        st.warning("The recording does not cover this window. Adjust it or skip this measurement.")
    else:
        st.info("Check the graph before confirming the calculation.")

    col1, col2 = st.columns(2)
    with col1:
        confirm = st.button(
            f"Use this window and calculate {muscle} max" if adjusting
            else f"Use ±2 sec and calculate {muscle} max",
            key=f"confirm_{marker_name}", type="primary", disabled=not complete,
        )
    with col2:
        if st.button("Back to ±2 sec" if adjusting else "Change window",
                     key=f"change_{marker_name}"):
            st.session_state[adjust_key] = not adjusting
            st.rerun()

    if st.button("Cannot find a usable window — skip max", key=f"skip_max_{marker_name}"):
        st.session_state.needs_manual_review = True
        advance_step()

    if confirm and complete:
        try:
            max_value = get_max_from_data(selected_channel, marker_time, fs, shift=shift)
        except ValueError as exc:
            st.error(f"{exc} Adjust the window or skip this measurement.")
            st.stop()
        st.session_state.results.setdefault(muscle, {})[marker_name] = {
            "value": float(max_value), "marker": marker_name,
            "shift": shift, "start": start_time, "end": end_time,
        }
        st.session_state.stage = "max_result"
        st.rerun()
    st.stop()


if st.session_state.stage == "max_result":
    muscle, marker_name = MVC_STEPS[st.session_state.current_step]
    mvc = st.session_state.results[muscle][marker_name]
    st.success(f"{muscle} MVC ({marker_name}) calculated")
    st.write(f"**{muscle} max:** {mvc['value']:.4f}")
    st.write(f"Shift: {mvc['shift']:.1f} seconds")
    st.caption(f"Final max window: {mvc['start']:.2f} to {mvc['end']:.2f} seconds")
    if st.button("Continue", key=f"continue_max_{marker_name}"):
        advance_step()
    st.stop()

# ============================================================
# 12. FINAL REVIEW
# ============================================================

if st.session_state.stage == 'review':
    st.subheader("Final results")

    results = st.session_state.results

    result_row = {
        "study_id": st.session_state.study_id,
        "CS baseline": results.get("CS", {}).get("baseline", {}).get("value"),
        "ZM baseline": results.get("ZM", {}).get("baseline", {}).get("value"),
        "CS MVC": results.get("CS", {}).get("Furrow2", {}).get("value"),
        "ZM MVC": results.get("ZM", {}).get("SMILE2", {}).get("value"),
        "ZM MVC (EyesWide1)": results.get("ZM", {}).get("EyesWide1", {}).get("value"),
        "CS MVC (Kiss1)": results.get("CS", {}).get("Kiss1", {}).get("value"),
        "needs_manual_review": st.session_state.needs_manual_review,
    }

    df = pd.DataFrame([result_row])
    st.dataframe(df, width='stretch', hide_index=True)

    if st.session_state.needs_manual_review:
        st.warning("Analysis finished. This recording needs manual review.")
    else:
        st.success("All six calculations are complete.")

    st.divider()
    if st.button("Save Results"):
        # Implement save/append workflow here
        if not st.session_state.study_id:
            st.error("No study_id provided.")
            st.stop()

        try:
            existing_data = pd.read_csv(CSV_PATH, dtype={"study_id": str})

            if st.session_state.study_id in existing_data['study_id'].values:
                st.warning("Study ID already exists")
            else:
                st.info("This study is new and can be added.")
                existing_data = pd.concat([existing_data, df], ignore_index=True)
                existing_data.to_csv(CSV_PATH, index=False)
                st.success(f"Study ID: {st.session_state.study_id} added successfully.")

        except FileNotFoundError:
            st.info("The CSV does not exists yet.")
            df.to_csv(CSV_PATH, index=False)
            st.success(f"File with study ID: {st.session_state.study_id} created successfully.")

    st.divider()
    st.caption(
        "Start a new file clears the current analysis, including unsaved results. "
        "The saved CSV will not be changed."
    )

    if st.button("Start a new file"):
        # TEST SUPPORT: Clear test mode before another recording is loaded.
        # Remove this assignment only when removing synthetic-data support entirely.
        st.session_state.is_test_data = False
        st.session_state.acq_data = None
        st.session_state.file_signature = None

        st.session_state.study_id = ""
        st.session_state.pop("study_id_input", None)

        st.session_state.results = {}
        st.session_state.needs_manual_review = False
        st.session_state.cal_error = None

        st.session_state.current_step = 0
        st.session_state.stage = "upload"

        for _, marker_name in MVC_STEPS:
            st.session_state.pop(f"adjust_max_window_{marker_name}", None)
            st.session_state.pop(f"shift_{marker_name}", None)

        st.rerun()
