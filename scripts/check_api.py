"""Send a synthetic image to explicitly test multimodal API connectivity."""
from io import BytesIO
from PIL import Image
from ttc3d.config import Settings
from ttc3d.context import image_block
from ttc3d.llm import VisionModel


def main():
    out = BytesIO()
    Image.new("RGB", (256, 256), (240, 15, 15)).save(out, "JPEG")
    answer = VisionModel(Settings.load()).ask(
        'Return only JSON {"color":"red|green|blue"} identifying the dominant image color.',
        [{"type":"text","text":"Identify the color in the image."}, image_block(out.getvalue())])
    if answer.get("color") != "red":
        raise SystemExit("API answered, but did not identify the image correctly.")
    print("Vision API test passed.")


if __name__ == "__main__":
    main()
