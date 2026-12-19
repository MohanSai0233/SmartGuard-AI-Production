from ultralytics import YOLO
from backend.settings import MODEL_PATH

model = YOLO(str(MODEL_PATH))

print("\n===== SMARTGUARD MODEL INSPECTION =====")
print("Model loaded successfully!")
print("\nNumber of classes:", len(model.names))

print("\nAvailable classes:")
for class_id, class_name in model.names.items():
    print(class_id, ":", class_name)

print("\nImportant classes:")
for class_id, class_name in model.names.items():
    if class_name.lower() in ["person", "helmet", "safety-vest"]:
        print(class_id, ":", class_name)