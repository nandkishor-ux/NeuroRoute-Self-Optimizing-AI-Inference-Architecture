import spaces
import gradio as gr
from backend.main import app as fastapi_app

@spaces.GPU
def _gpu_hook():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as demo:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nBackend is live. Use `/api/health` or `/docs`.")

app = gr.mount_gradio_app(fastapi_app, demo, path="/ui")
demo.launch(app=app)