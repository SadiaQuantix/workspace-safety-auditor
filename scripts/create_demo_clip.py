"""Create a short illustrative video from a user-selected local image."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.image.is_file() or args.output.exists() or args.output.suffix.lower() != ".mp4":
        parser.error("Provide an existing image and a new MP4 output path.")
    import cv2
    image = cv2.imread(str(args.image))
    if image is None:
        parser.error("The image could not be decoded.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    height, width = image.shape[:2]
    out_width, out_height, fps = 640, 480, 10
    writer = cv2.VideoWriter(str(args.output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (out_width, out_height))
    if not writer.isOpened():
        raise RuntimeError("Could not open the MP4 writer.")
    try:
        for frame in range(40):
            scale = 0.95 - 0.08 * (1 - abs(frame - 20) / 20)
            crop_w, crop_h = max(1, int(width * scale)), max(1, int(height * scale))
            x, y = (width - crop_w) // 2, (height - crop_h) // 2
            crop = image[y:y + crop_h, x:x + crop_w]
            writer.write(cv2.resize(crop, (out_width, out_height), interpolation=cv2.INTER_AREA))
    finally:
        writer.release()
    print(f"Illustrative clip: {args.output}")


if __name__ == "__main__":
    main()
