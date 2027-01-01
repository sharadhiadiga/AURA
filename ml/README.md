# AURA ML Training & Calibration Guide (Colab / Kaggle GPU)

Train the three modality models on a cloud GPU (Colab or Kaggle), calibrate them on validation logits, and copy the exported artifacts into `ml/artifacts/`.

## 1. Expected Artifacts in `ml/artifacts/`

- `ml/artifacts/face_resnet50.pt` — ResNet-50 emotion + V-A checkpoint
- `ml/artifacts/speech_cnn_bilstm.pt` — CNN-BiLSTM speech emotion checkpoint
- `ml/artifacts/text_distilbert/` — Fine-tuned DistilBERT directory (`config.json`, `model.safetensors`, tokenizer files)
- `ml/artifacts/calibration.json` — Validation-fitted temperature scalars (`{"face": ..., "speech": ..., "text": ...}`)

## 2. Step-by-Step Colab / Kaggle Setup

1. Open a GPU runtime (T4 or better) and clone this repository:
   ```bash
   git clone <your-repo-url> aura && cd aura
   pip install -r ml/requirements-ml.txt
   ```
2. **Prepare datasets** in `ml/data/` (never commit datasets):
   - **Text (GoEmotions):** Downloaded automatically by HuggingFace `datasets` (`google-research-datasets/go_emotions`), mapped 27→8 soft targets per TRD §4.3.
   - **Speech (RAVDESS / IEMOCAP):** Download RAVDESS (open research) into `ml/data/speech/ravdess/` (and optionally IEMOCAP if approved). Split strictly by speaker.
   - **Face (AffectNet / FERPlus fallback):** Request AffectNet access and place images + `labels.csv` (`path,label,valence,arousal`) in `ml/data/face/`. (`calm` has no AffectNet examples.)
3. **Train each modality** (reproducible seeds, saves best checkpoint on validation loss and exports `*_val_logits.npz`):
   ```bash
   python ml/training/text/train.py --epochs 10 --batch-size 32 --lr 2e-5
   python ml/training/speech/train.py --data-dir ml/data/speech/ravdess --epochs 30 --lr 5e-4
   python ml/training/face/train.py --data-dir ml/data/face --epochs 30 --batch-size 64 --lr 1e-4
   ```
   *(Quick smoke check on any machine: pass `--dry-run` to run 8 synthetic samples.)*
4. **Fit temperature calibration** on validation logits only (never test data):
   ```bash
   python ml/training/calibration/fit_temperature.py --logits-dir ml/artifacts --out ml/artifacts/calibration.json
   ```
5. **Copy artifacts** (`face_resnet50.pt`, `speech_cnn_bilstm.pt`, `text_distilbert/`, `calibration.json`) into your local `f:\AURA\ml\artifacts\` folder.

## 3. Dataset & Pretrained Model Licensing

- **AffectNet / IEMOCAP:** Non-commercial research licenses; require formal access approval.
- **RAVDESS:** CC BY-NC-SA 4.0 (non-commercial).
- **GoEmotions / DistilBERT (`distilbert-base-uncased`) / ResNet-50 (ImageNet):** Check dataset/model cards (Apache-2.0 / research terms) and record all licenses in `LICENSES.md` before any commercial release.
