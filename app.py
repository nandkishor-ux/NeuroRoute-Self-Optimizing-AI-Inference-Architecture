import spaces
import gradio as gr
from backend.main import app as fastapi_app

@spaces.GPU
def _keep_zerogpu_valid():
    return "ready"

with gr.Blocks(title="NeuroRoute API") as demo:
    gr.Markdown("## NeuroRoute Adaptive AI Inference API (`SNH-AI-02`)\nFastAPI backend active.")

# Let Gradio start the single server on port 7860 and attach FastAPI routes cleanly
demo.launch(server_name="0.0.0.0", server_port=7860, prevent_thread_lock=True)
demo.app.include_router(fastapi_app.router)
demo.block_thread()
