import spaces
import gradio as gr
from backend.main import app as fastapi_app

@spaces.GPU
def _keep_zerogpu_valid():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as blocks:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nFastAPI endpoints active at `/api/route`, `/api/benchmark`, and `/api/logs`.")

# Mount Gradio at /ui and expose FastAPI as the root ASGI app for Hugging Face's runner
app = gr.mount_gradio_app(fastapi_app, blocks, path="/ui")
