import os
import spaces
import uvicorn
import gradio as gr
from backend.main import app as fastapi_app

@spaces.GPU
def _keep_zerogpu_valid():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as ui_blocks:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nFastAPI endpoints active at `/api/route`, `/api/benchmark`, and `/api/logs`.")

app = gr.mount_gradio_app(fastapi_app, ui_blocks, path="/ui")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 7860)))
