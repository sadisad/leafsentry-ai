# Bundled One-Click Demo Samples Attribution

These five small test images are bundled exclusively for 1-click verification in the LeafSentry web workbench. Full training/evaluation datasets and model weights are not redistributed.

| File | Crop | Source Dataset | License | Notes |
| --- | --- | --- | --- | --- |
| `accepted-angular-leaf-spot.jpg` | Common bean (`bean`) | [AI-Lab-Makerere/beans](https://huggingface.co/datasets/AI-Lab-Makerere/beans) (`27aa014c`) | MIT | Held-out test leaf (`angular_leaf_spot`); also used as a cross-crop OOD check under `crop=paddy`. |
| `abstained-ambiguous-leaf.jpg` | Common bean (`bean`) | [AI-Lab-Makerere/beans](https://huggingface.co/datasets/AI-Lab-Makerere/beans) (`27aa014c`) | MIT | Held-out test leaf exhibiting borderline class probabilities. |
| `abstained-underexposed.jpg` | Common bean (`bean`) | Derivative of [AI-Lab-Makerere/beans](https://huggingface.co/datasets/AI-Lab-Makerere/beans) | MIT | Darkened test derivative exercising the pre-inference image-quality gate. |
| `paddy-blast.jpg` | Rice (`paddy`) | [Paddy Doctor](https://huggingface.co/datasets/anthony2261/paddy-disease-classification) (`774edfc6`, row 1301) | CC BY 4.0 | Resized to <=512px JPEG (`blast` class). |
| `paddy-healthy.jpg` | Rice (`paddy`) | [Paddy Doctor](https://huggingface.co/datasets/anthony2261/paddy-disease-classification) (`774edfc6`, row 7800) | CC BY 4.0 | Resized to <=512px JPEG (`normal` class). |
