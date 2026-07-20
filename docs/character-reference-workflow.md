# Character reference workflow

The canonical files in `references/characters` are the design authority.
Generated beauty renders are never allowed to become substitute references.

- Komugi and Mochiushi require orthographic front, right and back approval.
- Mofujii currently has front-view approval only. Right and back remain explicitly provisional.
- A visible feature absent from an approved reference is removed unless the user first approves a revised turnaround.
- Silhouette and facial landmarks are measured before material polish is evaluated.

Every Blender build writes fixed-camera QA views to `blender/turnarounds`.
`audit_character_assets.py` then validates source-reference metadata, approved
views, required animation nodes, forbidden legacy meshes and triangle budgets.

An asset may be shipped only after its GLB audit passes and its three-view render
has been compared against the approved reference. A front-only match is not a
three-view pass.
