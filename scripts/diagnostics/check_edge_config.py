
import onnxruntime as ort

from backend.edge_config import (
    MODEL_PATH,
    CAMERA_ID,
    IMAGE_SIZE,
    DEPLOYMENT_MODE
)

print("\n==============================")
print("SMARTGUARD EDGE SYSTEM")
print("==============================")

print("Model:", MODEL_PATH)
print("Camera:", CAMERA_ID)
print("Image size:", IMAGE_SIZE)
print("Deployment:", DEPLOYMENT_MODE)

session = ort.InferenceSession(
    str(MODEL_PATH),
    providers=["CPUExecutionProvider"]
)

print("\nONNX Runtime initialized!")

print(
    "Execution providers:",
    session.get_providers()
)

print(
    "Input information:",
    session.get_inputs()[0].shape
)

print(
    "Output information:",
    session.get_outputs()[0].shape
)

print("\nEdge configuration test completed!")
