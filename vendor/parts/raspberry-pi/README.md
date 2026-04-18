Source: Official Raspberry Pi Product Information Portal
File: `raspberry-pi-3-model-b-mechanical-drawing.dxf`
URL: `https://pip-assets.raspberrypi.com/categories/520-raspberry-pi-3-model-b/documents/RP-008334-DS-1-raspberry-pi-3-b-mechanical-drawing.dxf`
Downloaded: 2026-04-17

Trusted for:
- Board outline and origin for Raspberry Pi 3 Model B

Not trusted for:
- 3D connector envelopes
- Mount-hole geometry, because the `BOARD_OUTLINE` DXF layer only contains the board perimeter

Port opening placement in `backend/models/current.py` still comes from the official Raspberry Pi 3 Model B mechanical drawing PDF, and the imported community STEP is checked against that same drawing before use:
`https://pip-assets.raspberrypi.com/categories/520-raspberry-pi-3-model-b/documents/RP-008335-DS-1-raspberry-pi-3-b-mechanical-drawing.pdf`

Source: Community reference model by MisterBiggs / Anson
File: `rough-pi-model-bplus.step`
Landing page: `https://thangs.com/designer/MisterBiggs/3d-model/Simple%20Raspberry%20Pi%203%20Model%20B%2B%20Model-15812`
Direct file URL: `https://gitlab.com/MisterBiggs/MyModels/raw/0e57323325c75e175542afb2fc1963708e6ec549/Rough%20Pi%20Model/Rough%20Pi%20Model.step?inline=false`
Downloaded: 2026-04-17

Trusted for:
- Visual 3D connector envelope reference in the live preview
- Approximate connector-envelope placement for case opening alignment

Not trusted for:
- Exact Raspberry Pi 3 Model B component-by-component fidelity, because the file is labeled as a simple Raspberry Pi 3 Model B+ model
- Raspberry Pi mounting-hole positions
- Manufacturing-critical connector shell tolerances without checking the official Raspberry Pi 3 Model B drawing
