# Fruit Counter model

The Fruit Counter counts with **MobileSAM**, a small version of Meta's Segment Anything model, run on the
computer's processor with onnxruntime. It outlines things in a picture; `apps/fruit_model.py` decides which
outlines are the things to count.

| File | What it is |
|---|---|
| `mobile_sam_image_encoder.onnx` | Reads a picture once (about half a second) |
| `sam_mask_decoder_multi.onnx` | Outlines the thing at a point or in a box (about 0.03 s per question) |

Licences: MobileSAM (https://github.com/ChaoningZhang/MobileSAM) and Segment Anything
(https://github.com/facebookresearch/segment-anything) are Apache-2.0. These ONNX files were exported from the
MobileSAM weights (https://huggingface.co/dhkim2810/MobileSAM) and published under the MIT licence.

Without these files the Fruit Counter still works, with the plain counter (less accurate, no count modes for groups).

# Pressure gauge models

| File | What it does |
|---|---|
| `gauge_find.onnx` | Finds 10 fixed points of the dial in the whole photo, turned any way |
| `gauge_fine.onnx` | Finds them again, precisely, on the straightened dial |
| `gauge_read.onnx` | Finds the needle on the dial unrolled into a strip |

Our own, trained with `tools/pressure/` on 1,390 photos of the Baxlo F0 gauge (December 2026). The clear photos were
measured automatically (about 1,000); the models learned from those, also blurred, dark, washed out and with the needle
drawn at other values. On 139 photos of inspections kept out of the training: typically 0.3 off, 96% within 1, all within 2.

To train again (needs torch, which the app itself doesn't): put the photos in `Pressures Examples` next to the repo, then
`align.py`, `refine.py`, `train_find.py find 24`, `train_read.py 24`, `train_find.py fine 24` and `export.py ../models`.
The measurements and the trained weights are kept outside the repo, in `Pressure training`.
