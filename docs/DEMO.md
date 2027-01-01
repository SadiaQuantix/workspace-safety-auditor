# Portfolio demo and recording plan

## Recording target

Create a 2–3 minute screen recording from the running application. Record the actual app; do not fabricate screenshots or present synthetic frames as real camera footage. Use a clean test account and sample images/video that may be shared publicly. Hide account email, credentials, private site details and employee information.

## Suggested narration and walkthrough

1. **Introduction (10–15 sec):** “Workspace Safety Auditor is a computer-vision decision-support dashboard for reviewing visible PPE observations. Every alert remains unverified until a person reviews it.”
2. **Image Detection (25 sec):** Upload a permitted sample image, run detection, show annotated boxes and confidence values. Explain that predictions are not confirmed incidents.
3. **Video Analysis (25 sec):** Process a short permitted clip, show the annotated output and anonymous track CSV export.
4. **Evidence Review (20 sec):** Open one observation, show evidence and explain UNVERIFIED / CONFIRMED / FALSE_POSITIVE human review.
5. **Alerts and Reports (20 sec):** Show alert lifecycle, filters, date range and CSV export.
6. **Laptop Webcam (15 sec):** Show the separate browser webcam panel and its permission/status handling if a webcam is available. Do not imply that a physical camera was tested when it was not.
7. **CCTV feature (25 sec):** Show the separate CCTV tab, account-private camera profile registration, LAN/RTSP instructions and remote preview panel. If no physical camera is available, use the site agent `--test-pattern` option and label the footage **SYNTHETIC TEST — NO PHYSICAL CAMERA**. This proves account login and preview transport only, not RTSP compatibility or PPE accuracy.
8. **Close (10 sec):** State the limitations: field accuracy requires independent labelled site footage, human review is mandatory, and physical RTSP acceptance depends on the target camera/NVR and network.

## Synthetic CCTV transport test

The connector can publish a clearly labelled synthetic test pattern without connecting to a physical camera:

```powershell
WorkspaceSafetyCCTV.exe --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5 --test-pattern
```

Use a camera profile belonging to the signed-in test account. Confirm the hosted CCTV tab shows the synthetic preview and the agent status. Stop the connector with Ctrl+C. Never describe this as a real camera test.

## Optional illustrative motion clip

To make a short motion clip from an image you are permitted to use:

```bash
python scripts/create_demo_clip.py --image path/to/image.jpg --output outputs/demo/illustrative.mp4
```

This clip is a camera movement over a still image. It demonstrates the video workflow and does not measure real-world tracking accuracy.

## Publishing checklist

- [ ] Capture genuine screenshots from the deployed application.
- [ ] Record the walkthrough above and review the exported video end-to-end.
- [ ] Remove personal data, credentials, private camera URLs and employee identifiers.
- [ ] Clearly label synthetic CCTV footage.
- [ ] Include model limitations and human-review requirement in the video description.
- [ ] Add the verified screenshots/video to the repository or portfolio release.
- [ ] Link the live app and repository in the LinkedIn project post.

No finished video or verified app screenshots are committed yet; do not claim those deliverables are complete until the real recording has been created and reviewed.
