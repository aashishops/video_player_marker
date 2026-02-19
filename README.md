# Video Annotation Tool

A streamlined, keyboard-driven application for annotating video segments. Designed for efficiency, this tool allows you to quickly mark start and end frames for events within a video and export the data to CSV.

## Features
- **Keyboard-First Interface**: Optimized for speed with comprehensive hotkeys.
- **Frame-Accurate Navigation**: Step through videos frame-by-frame.
- **Auto-Save & Resume**: Automatically saves your progress to a checkpoint file so you never lose work.
- **CSV Export**: Saves annotations directly to `output_annotations.csv`.

## Installation

1.  **Install Dependencies**:
    Ensure you have Python installed, then run:
    ```bash
    pip install -r requirements.txt
    ```
    *(Dependencies: `PyQt5`, `opencv-python`, `numpy`)*

2.  **Run the Application**:
    ```bash
    python main.py
    ```

## Usage Guide

The tool is designed to be used almost entirely with the keyboard. There are no on-screen playback buttons to avoid focus issues.

### 1. Loading Videos
*   Press **`O`** to open the file dialog.
*   Select the **folder** containing your video files.
*   The first video in the folder will load automatically.

### 2. Navigation Controls
*   **SPACE**: Play / Pause video.
*   **LEFT Arrow**: Go back 1 frame.
*   **RIGHT Arrow**: Go forward 1 frame.
*   **Z**: Load the **Previous** video in the folder.
*   **X**: Load the **Next** video in the folder.

### 3. Annotation Workflow
1.  **Find Frames**: Use the navigation keys to find the exact start and end frame numbers for your event.
2.  **Add Row**: Press **`N`** to add a new annotation row. It will pre-fill with the current frame number.
3.  **Edit**: Double-click a cell (or start typing) to manually enter the correct Start and End frame numbers.
4.  **Save**: Press **`ENTER`** (Return) to save all annotations to the CSV file.
5.  **Delete**: Select a row and press **`DEL`** to remove it.

### 4. Output
*   Annotations are saved to `output_annotations.csv` in the same directory as the tool.
*   The tool saves the state (current video, frame, and annotations) to `.checkpoint.json` automatically, allowing you to resume if you close the app.
