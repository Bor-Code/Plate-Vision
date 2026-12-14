# Kaggle Veri Seti ve Özel TR Plaka Modeli Eğitimi

Bu rehber, **Plate-Vision** içindeki Active Learning inceleme akışıyla düzeltilen zor örnekleri ve Kaggle üzerindeki gerçek araç plaka veri setlerini (`pascal_voc_xml`, `yolo_directory`, `coco_json`, `ccpd_filename`) kullanarak özel bir YOLO plaka dedektörü eğitmek için hazırlanmıştır.

## 1. Veri Setini Hazırlama ve Bölme (`--dry-run`)

Kaggle veri setini indirdikten sonra örneğin `data/kaggle_tr_plates/` klasörüne çıkarın ve ön kontrol / YOLO veri dışa aktarımı çalıştırın:

```powershell
.venv\Scripts\python.exe scripts/train_kaggle_yolo_alpr.py `
  --kaggle-dir data/kaggle_tr_plates `
  --format pascal_voc_xml `
  --country-code TR `
  --output-dir artifacts/kaggle_yolo `
  --epochs 60 `
  --imgsz 640 `
  --dry-run
```

Bu adım şunları üretir:
- `artifacts/kaggle_yolo/yolo/dataset.yaml` (train/val/test ayrıştırılmış YOLO veri seti)
- `artifacts/kaggle_yolo/recognizer/*.jsonl` (OCR eğitim/doğrulama listeleri)
- `artifacts/kaggle_yolo/training_plan.json` (önerilen eğitim komutu ve özet)

## 2. Google Colab (Ücretsiz T4 GPU) veya Yerel GPU Üzerinde Eğitim

```bash
pip install ultralytics
python scripts/train_kaggle_yolo_alpr.py \
  --kaggle-dir data/kaggle_tr_plates \
  --format pascal_voc_xml \
  --country-code TR \
  --output-dir artifacts/kaggle_yolo \
  --model yolo11s.pt \
  --epochs 60 \
  --imgsz 640
```

Eğitim bittiğinde script modeli otomatik olarak ONNX formatına aktarır.

## 3. Active Learning İnceleme Akışı

Web arayüzündeki **Aktif Öğrenme** sekmesinde düşük güven skorlu plakaları:
- **Onayla** (`approved`)
- **Düzelt** (`corrected`, doğru plaka metniyle)
- **Reddet** (`rejected`)

butonlarıyla etiketleyip `POST /v1/active-learning/reviewed/export` üzerinden eğitim manifestosu olarak dışa aktarabilirsiniz.
