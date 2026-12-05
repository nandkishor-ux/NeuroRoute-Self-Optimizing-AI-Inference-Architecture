import os
import spaces
import gradio as gr
import uvicorn
from backend.main import app

@spaces.GPU
def _gpu_hook():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as demo:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nBackend is live. Use `/api/health` or `/docs`.")

app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(app, host="0.0.0.0", port=port)