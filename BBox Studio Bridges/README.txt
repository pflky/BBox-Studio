BBox Studio — ComfyUI & Forge Neo bridges
=========================================

1) ComfyUI custom node
----------------------
Copy ComfyUI/custom_nodes/ComfyUI-BBoxStudio into <ComfyUI>/custom_nodes/
Restart ComfyUI. Add: BBox Studio → BBox Studio Prompt

Wire its STRING output to your positive CLIP Text Encode.

When BBox Studio sends a prompt, the node's "received" field fills with the
JSON immediately (no queue required). Queue the workflow when you want that
text to flow into the rest of the graph.

Bridge port: 127.0.0.1:18981

2) Forge Neo extension
----------------------
Copy ForgeNeo/extensions/bbox-studio-bridge into <webui>/extensions/
Restart the WebUI. Tab-less; fills txt2img positive prompt automatically.

Bridge port: 127.0.0.1:18982

3) BBox Studio
--------------
Status bar shows Send Prompt + Paired labels when a bridge is reachable.
