import io
import torch
from fastapi import FastAPI, File, UploadFile, Form
from PIL import Image
from transformers import AutoModelForCausalLM, AutoProcessor

app = FastAPI(title="OCRia-nano-1 API")

MODEL_ID = "llamaindex/OCRia-nano-1"
device = "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.bfloat16 if device == "cuda" else torch.float32

print(f"Loading {MODEL_ID} on {device}...")
processor = AutoProcessor.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=dtype,
    trust_remote_code=True
).to(device)
model.eval()


@app.post("/ocr")
async def run_ocr(
    file: UploadFile = File(...),
    prompt: str = Form("Extract all text from this image in Markdown format.")
):
    image_bytes = await file.read()
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image"},
                {"type": "text", "text": prompt},
            ],
        }
    ]

    text_prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(text=[text_prompt], images=[image], return_tensors="pt").to(device)

    with torch.no_grad():
        generated_ids = model.generate(
            **inputs,
            max_new_tokens=2048,
            do_sample=False
        )

    # Trim input tokens from output
    generated_ids_trimmed = [
        out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
    ]
    output_text = processor.batch_decode(
        generated_ids_trimmed, skip_special_tokens=True
    )[0]

    return {"filename": file.filename, "text": output_text}


@app.get("/health")
def health_check():
    return {"status": "ok", "device": device}
