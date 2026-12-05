import os
import uvicorn
import gradio as gr
from backend.main import app as fastapi_app

with gr.Blocks(title="NeuroRoute API") as demo:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nBackend is live. Use `/api/health` or `/docs`.")

app = gr.mount_gradio_app(fastapi_app, demo, path="/ui")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(app, host="0.0.0.0", port=port)
