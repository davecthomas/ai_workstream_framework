# Workstream Diagram Generator

Generate swimlane-style workstream flow diagrams (Engineering, Sales, Finance, etc.) as PNGs from a YAML config file.

This repo has two moving parts:

- `workstreams.yaml` (the source of truth for workflows, categories, layout, and colors)
- `generate_workstream_diagrams.py` (renders PNGs from the YAML)

---

## Requirements

- Python 3.10+ recommended
- Packages:
  - `pillow`
  - `pyyaml`

---

## Setup with a virtual environment

Use a virtual environment so packages are not installed globally.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install pillow pyyaml
```

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install pillow pyyaml
```

To deactivate when done:

```bash
deactivate
```

---

## Quick start

1. Put these two files in the same directory:

   - `generate_workstream_diagrams.py`
   - `workstreams.yaml`

2. Run:

```bash
python generate_workstream_diagrams.py
```

3. Output:

- PNGs are written to the directory configured by `output_directory` in `workstreams.yaml`
- Default: `out_workstream_diagrams/`

---

## Files

### `workstreams.yaml`

This is where you edit everything.

It contains:

- `categories`: the 4 required categories (and their styles)
- `theme`: background, panels, lane labels, arrows, task box outline, legend text
- `layout`: canvas size and spacing for lanes/tasks/legend
- `legend.category_order`: controls legend ordering and enforces 4 categories
- `diagrams`: one or more diagrams, each with lanes and tasks

---

## How to edit workflows

All workflows are defined under:

```yaml
diagrams:
  - title: 'Engineering Workstream Analysis'
    output_filename: 'engineering_workstream_analysis.png'
    lanes:
      - lane_name: 'Analysis'
        tasks:
          - label: 'Backlog Analysis'
            category: 'untapped'
```

### Add a new diagram

Add another item under `diagrams`:

```yaml
diagrams:
  - title: 'Customer Support Workstream Analysis'
    output_filename: 'support_workstream_analysis.png'
    lanes:
      - lane_name: 'Intake'
        tasks:
          - label: 'Ticket triage'
            category: 'toil'
```

### Add a lane to an existing diagram

```yaml
lanes:
  - lane_name: 'Discovery'
    tasks:
      - label: 'Stakeholder interviews'
        category: 'bottleneck'
```

### Add or change tasks

Each task is just:

```yaml
- label: 'Some task name'
  category: 'obvious'
```

---

## Theme settings

Use `theme` for colors and line sizes:

```yaml
theme:
  background_rgb: [255, 255, 255]
  panel_rgb: [255, 255, 255]
  panel_border_rgb: [200, 200, 200]
  title_text_rgb: [0, 0, 0]
  lane_label_fill_rgb: [230, 230, 230]
  lane_label_border_rgb: [180, 180, 180]
  lane_label_text_rgb: [0, 0, 0]
  arrow_rgb: [140, 140, 140]
  arrow_line_width_px: 6
  task_connector_arrow_head_length_px: 24
  task_connector_arrow_head_half_height_px: 12
  task_box_outline_width_px: 5
  legend_text_rgb: [0, 0, 0]
```

- `arrow_rgb`: color for arrows between task boxes and the final lane arrow.
- `arrow_line_width_px`: line thickness for arrows.
- `task_connector_arrow_head_length_px` and `task_connector_arrow_head_half_height_px`: size of the arrowheads between task boxes.
- `task_box_outline_width_px`: outline thickness for task boxes.

---

## Categories and legend behavior

The generator supports exactly 4 categories:

- `obvious`
- `untapped`
- `bottleneck`
- `toil`

These live under:

```yaml
categories:
  obvious:
    display_name: 'Obvious opportunity'
    fill_rgb: [255, 255, 255]
    border_rgb: [120, 120, 120]
    text_rgb: [0, 0, 0]
```

### Important: Legend enforcement

The legend order is controlled by:

```yaml
legend:
  category_order: ['obvious', 'untapped', 'bottleneck', 'toil']
```

The program validates that:

- all 4 categories are present
- no unknown categories are included
- the legend cannot silently render incorrectly

If `category_order` is missing one of the 4 categories, the program will fail fast with a clear error.

---

## Layout tuning

Most visual problems come down to layout values. Start here:

```yaml
layout:
  canvas_width_px: 2400
  canvas_height_px: 1350
  task_box_width_px: 280
  task_box_height_px: 100
```

Common adjustments:

### Make everything bigger (higher resolution)

Increase:

- `canvas_width_px`
- `canvas_height_px`

Example:

```yaml
layout:
  canvas_width_px: 3200
  canvas_height_px: 1800
```

### Reduce text wrapping by making boxes wider

Increase:

- `task_box_width_px`

### Fit more lanes vertically

Reduce:

- `lane_height_px`
- `lane_gap_px`

### Fit more tasks horizontally

Reduce:

- `task_box_width_px`
- `task_box_gap_px`

---

## Fonts

The script attempts to load a common TTF font automatically. If you want to force a specific font:

- edit `str_font_path` inside `generate_workstream_diagrams.py`
- point it to a local `.ttf` file on your machine

Example (macOS):

```python
str_font_path: str | None = "/System/Library/Fonts/Supplemental/Arial.ttf"
```

If no TTF is found, it will fall back to the default PIL bitmap font (which is less crisp).

---

## Running with a custom config path

By default, the script loads `workstreams.yaml` from the same folder as the script.

To load a different YAML file:

```bash
python generate_workstream_diagrams.py --config /path/to/workstreams.yaml
```

---

## Troubleshooting

### Error: "legend.category_order must contain exactly these 4 keys..."

Fix `workstreams.yaml`:

```yaml
legend:
  category_order: ['obvious', 'untapped', 'bottleneck', 'toil']
```

### Error: "Invalid category '...'"

A task category must be one of:

- `obvious`
- `untapped`
- `bottleneck`
- `toil`

### Output diagrams are too cramped

Increase canvas size:

```yaml
layout:
  canvas_width_px: 3200
  canvas_height_px: 1800
```

Or reduce:

- `task_box_width_px`
- `task_box_gap_px`

### Text looks low quality

Set a real TTF font path in `generate_workstream_diagrams.py` (see Fonts section).

---

## License

Internal tooling / educational use.
