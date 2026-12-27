# Portfolio demo

## Suggested walkthrough

1. Open the dashboard and explain that detections are potential observations requiring review.
2. Analyze a locally available image with Image Detection. Show the annotated result and the review queue.
3. Analyze a short recorded video. Show anonymous track labels and the track CSV download.
4. Open Live Monitoring if a camera is available. Demonstrate the camera status and optional alert tone.
5. Show the Reports page with a date filter and a CSV export.
6. Close with the validation limitations and the need for independent site evaluation.

## Illustrative clip

To make a short motion clip from an image you are permitted to use, run

```bash
python scripts/create_demo_clip.py --image path/to/image.jpg --output outputs/demo/illustrative.mp4
```

This clip is a camera movement over a still image. It demonstrates the video workflow and does not measure real-world tracking accuracy.

Do not include private employee records or site evidence in a public portfolio demo without the appropriate permission.
