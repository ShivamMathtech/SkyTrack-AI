# SkyTrack AI — Video & Camera Analytics

A desktop computer-vision application for analysing:

- uploaded video files;
- laptop, USB, or capture-card cameras;
- multiple objects with persistent tracking IDs;
- a user-selected region of interest (ROI);
- the classes and confidence scores of objects inside the ROI;
- annotated snapshots, recordings, and CSV/JSON results.

The interface is inspired by a drone operations dashboard, but the application works with any ordinary camera or saved video.

## Responsible-use note

Use this software only on footage and camera streams you are authorised to analyse. It is intended for development, research, inspection, traffic/warehouse analytics, and other lawful non-weapon applications. Detection labels are model predictions and can be wrong; do not use them as the sole basis for safety-critical decisions.

## Main features

- PySide6 dark desktop dashboard
- Video-file and live-camera input
- Ultralytics YOLO semantic detection
- ByteTrack multi-object tracking
- Drag-to-select ROI
- Live ROI object identification
- Object table with track ID, class, confidence, and ROI membership
- Class distribution and performance metrics
- Annotated video recording
- Full-frame snapshots and ROI crops
- Sampled CSV/JSON detection export
- OpenCV motion-detection fallback when YOLO cannot load

## Requirements

Recommended:

- Windows 10/11 or modern Linux
- Python 3.10–3.12
- Webcam or video file
- 8 GB RAM
- Internet access on the first run if using a standard model name such as `yolo11n.pt`

A CUDA GPU is optional. Choose `cpu` in the UI when using an integrated Intel/AMD GPU.

## Windows installation

1. Extract the ZIP.
2. Double-click `setup_windows.bat`.
3. After installation, double-click `run_windows.bat`.
4. Keep `yolo11n.pt` selected for the lightest standard detector.
5. Click **Open Video** or **Start Camera**.

The first YOLO run may download model weights. To use your own model, place `best.pt` in the project folder and select or type `best.pt` in the model field.

## Manual installation

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

Linux/macOS:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

## How to select and identify an ROI

1. Start a video or camera.
2. Press and drag the left mouse button over the video.
3. Release to create `ROI-01`.
4. Objects whose centre or sufficient bounding-box area intersects the ROI are highlighted in yellow.
5. The ROI Inspector displays the primary object and class counts.
6. Use **Save ROI Crop** to save the selected region.

Select a small but complete region around the target. A region that cuts through only a tiny part of an object may not count as an ROI match.

## Camera selection

- `Camera 0` usually means the built-in webcam.
- `Camera 1` usually means the first USB camera.
- Capture cards may appear at a higher index.

Close other applications using the camera before starting it here.

## Custom YOLO model

Train or obtain a compatible Ultralytics detection model and place its weights in the project directory:

```text
SkyTrack_AI_Video_Analytics/
├── best.pt
└── run.py
```

Type `best.pt` in the model field before starting a source.

## Export behaviour

To keep files manageable, detection rows are sampled once per second. Each row contains:

- timestamp;
- frame number;
- track ID;
- class;
- confidence;
- bounding-box coordinates;
- whether the object was inside the ROI;
- active detector backend.

## Fallback mode

If Ultralytics or its deep-learning dependencies cannot load, the app switches to OpenCV motion detection. Fallback mode:

- tracks moving regions;
- labels them as `motion`;
- still supports ROI, snapshots, recording, and export;
- cannot identify semantic classes such as person, car, truck, or bicycle.

Install `requirements.txt` successfully to enable semantic YOLO labels.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Project structure

```text
app/
├── detector.py       YOLO and OpenCV fallback detectors
├── geometry.py       ROI geometry and coordinate mapping
├── main.py           application entry point
├── main_window.py    dashboard UI and export logic
├── models.py         detection data model
├── styles.py         dark UI stylesheet
├── video_worker.py   video capture, tracking, annotation, recording
└── widgets.py        ROI-enabled video canvas
tests/
└── test_geometry.py
```

## Common fixes

### Camera does not open

- Try Camera 1 or Camera 2.
- Close Zoom, Teams, OBS, or browser tabs using the camera.
- Check Windows Camera privacy permissions.
- Reconnect the USB camera or capture card.

### YOLO is slow

- Use `yolo11n.pt`.
- Reduce the input video resolution.
- Select a CUDA device only when a compatible NVIDIA setup exists.
- Select `cpu` for machines without CUDA.

### Model cannot be downloaded

Download compatible weights on another connection, copy the `.pt` file into the project folder, and enter the local filename in the model field.

### `No module named PySide6` or `cv2`

Activate `.venv`, then run:

```bash
python -m pip install -r requirements.txt
```

## Limitations

- The standard COCO model recognises only its trained classes.
- Tiny, blurred, occluded, or top-down objects may be missed.
- Track IDs can change after long occlusion or scene cuts.
- This starter does not control a drone, gimbal, GPS, or flight mission.
- It does not perform face recognition or identity lookup.

## Next production upgrades

- RTSP/ONVIF stream input
- geofenced zones and line-crossing analytics
- PostgreSQL event storage
- FastAPI remote dashboard
- custom aerial-object training
- segmentation masks
- multi-camera re-identification
- Docker packaging and GPU deployment
