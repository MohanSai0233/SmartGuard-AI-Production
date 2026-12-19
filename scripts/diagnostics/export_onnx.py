
from ultralytics import YOLO
from backend.settings import MODEL_PATH

print("Loading SH17 model...")

model = YOLO(str(MODEL_PATH))

print("Model loaded successfully!")

print("\nExporting model to ONNX...")

onnx_path = model.export(
    format="onnx",
    imgsz=640,
    simplify=True,
    dynamic=False
)

print("\nONNX export completed!")

print("Exported model:", onnx_path)
