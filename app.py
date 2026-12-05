import os
import spaces
import gradio as gr
from fastapi import FastAPI
from backend.main import app as fastapi_app

@spaces.GPU
def _gpu_hook():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as demo:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nBackend is live. Use `/api/health` or `/docs`.")

app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("GRADIO_SERVER_PORT", os.environ.get("PORT", 7860)))
    uvicorn.run(app, host="0.0.0.0", port=port)