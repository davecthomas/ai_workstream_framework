"""
generate_workstream_diagrams.py

Generates swimlane-style workstream diagrams as PNGs using a YAML definition file.

Required packages:
    pip install pillow pyyaml

Default behavior:
    - Loads workstreams.yaml from the same directory as this script
    - Writes output PNGs to the YAML output_directory

Typography configuration (recommended):
Add this section to workstreams.yaml to control font sizes without touching code:

typography:
  title_font_size_px: 72
  lane_font_size_px: 34
  task_font_size_px: 26
  legend_font_size_px: 22

If typography is missing, the script uses readable defaults (large title, medium boxes, small legend).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Literal, TypedDict, cast

import yaml
from PIL import Image, ImageDraw, ImageFont


CategoryKey = Literal["obvious", "untapped", "bottleneck", "toil"]


class CategoryStyle(TypedDict):
    display_name: str
    fill_rgb: tuple[int, int, int]
    border_rgb: tuple[int, int, int]
    text_rgb: tuple[int, int, int]


class ThemeDefinition(TypedDict):
    background_rgb: tuple[int, int, int]
    panel_rgb: tuple[int, int, int]
    panel_border_rgb: tuple[int, int, int]
    title_text_rgb: tuple[int, int, int]
    lane_label_fill_rgb: tuple[int, int, int]
    lane_label_border_rgb: tuple[int, int, int]
    lane_label_text_rgb: tuple[int, int, int]
    arrow_rgb: tuple[int, int, int]
    arrow_line_width_px: int
    task_connector_arrow_head_length_px: int
    task_connector_arrow_head_half_height_px: int
    task_box_outline_width_px: int
    legend_text_rgb: tuple[int, int, int]


class LayoutDefinition(TypedDict):
    canvas_width_px: int
    canvas_height_px: int

    margin_left_px: int
    margin_right_px: int
    margin_top_px: int
    margin_bottom_px: int

    title_height_px: int
    panel_padding_px: int

    lane_height_px: int
    lane_gap_px: int

    lane_label_width_px: int
    lane_label_padding_px: int

    task_box_width_px: int
    task_box_height_px: int
    task_box_gap_px: int
    connector_gap_px: int

    arrow_head_length_px: int
    arrow_head_half_height_px: int

    corner_radius_px: int

    legend_height_px: int
    legend_item_gap_px: int
    legend_swatch_size_px: int


class TypographyDefinition(TypedDict):
    title_font_size_px: int
    lane_font_size_px: int
    task_font_size_px: int
    legend_font_size_px: int


class TaskDefinition(TypedDict):
    label: str
    category: CategoryKey


class LaneDefinition(TypedDict):
    lane_name: str
    list_dict_tasks: list[TaskDefinition]


class DiagramDefinition(TypedDict):
    title: str
    output_filename: str
    list_dict_lanes: list[LaneDefinition]


class LegendDefinition(TypedDict):
    list_category_order: list[CategoryKey]


class WorkstreamsConfig(TypedDict):
    version: int
    output_directory: str
    dict_category_styles: dict[CategoryKey, CategoryStyle]
    dict_theme: ThemeDefinition
    dict_layout: LayoutDefinition
    dict_typography: TypographyDefinition
    dict_legend: LegendDefinition
    list_dict_diagrams: list[DiagramDefinition]


class WorkstreamsYamlLoader:
    @staticmethod
    def load_config_from_yaml(path_yaml_file: Path) -> WorkstreamsConfig:
        if not path_yaml_file.exists():
            raise FileNotFoundError(
                f"Could not find YAML config file at: {path_yaml_file}. "
                "Create workstreams.yaml next to the script or pass --config."
            )

        with path_yaml_file.open("r", encoding="utf-8") as file_handle:
            dict_yaml_root_untyped: Any = yaml.safe_load(file_handle)

        dict_yaml_root: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
            value=dict_yaml_root_untyped,
            context="YAML root",
        )

        int_version: int = WorkstreamsYamlLoader._require_int(
            value=dict_yaml_root.get("version"),
            context="version",
        )

        str_output_directory: str = WorkstreamsYamlLoader._require_str(
            value=dict_yaml_root.get("output_directory"),
            context="output_directory",
        )

        dict_categories_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
            value=dict_yaml_root.get("categories"),
            context="categories",
        )
        dict_category_styles: dict[CategoryKey, CategoryStyle] = (
            WorkstreamsYamlLoader._parse_categories(
                dict_categories_raw=dict_categories_raw
            )
        )

        dict_theme_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
            value=dict_yaml_root.get("theme"),
            context="theme",
        )
        dict_theme: ThemeDefinition = WorkstreamsYamlLoader._parse_theme(
            dict_theme_raw=dict_theme_raw
        )

        dict_layout_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
            value=dict_yaml_root.get("layout"),
            context="layout",
        )
        dict_layout: LayoutDefinition = WorkstreamsYamlLoader._parse_layout(
            dict_layout_raw=dict_layout_raw
        )

        dict_typography_raw_untyped: Any = dict_yaml_root.get("typography")
        dict_typography: TypographyDefinition = WorkstreamsYamlLoader._parse_typography(
            dict_typography_raw_untyped=dict_typography_raw_untyped
        )

        dict_legend_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
            value=dict_yaml_root.get("legend"),
            context="legend",
        )
        dict_legend: LegendDefinition = WorkstreamsYamlLoader._parse_legend(
            dict_legend_raw=dict_legend_raw,
            dict_category_styles=dict_category_styles,
        )

        list_diagrams_raw: list[Any] = WorkstreamsYamlLoader._require_list(
            value=dict_yaml_root.get("diagrams"),
            context="diagrams",
        )
        list_dict_diagrams: list[DiagramDefinition] = (
            WorkstreamsYamlLoader._parse_diagrams(
                list_diagrams_raw=list_diagrams_raw,
                dict_category_styles=dict_category_styles,
            )
        )

        dict_config: WorkstreamsConfig = {
            "version": int_version,
            "output_directory": str_output_directory,
            "dict_category_styles": dict_category_styles,
            "dict_theme": dict_theme,
            "dict_layout": dict_layout,
            "dict_typography": dict_typography,
            "dict_legend": dict_legend,
            "list_dict_diagrams": list_dict_diagrams,
        }
        return dict_config

    @staticmethod
    def _parse_categories(
        dict_categories_raw: dict[str, Any],
    ) -> dict[CategoryKey, CategoryStyle]:
        # Enforce the 4 canonical categories to prevent legend mismatch.
        list_required_category_keys: list[CategoryKey] = [
            "obvious",
            "untapped",
            "bottleneck",
            "toil",
        ]

        dict_category_styles: dict[CategoryKey, CategoryStyle] = {}
        for category_key in list_required_category_keys:
            dict_category_raw_value: Any = dict_categories_raw.get(category_key)
            dict_category_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
                value=dict_category_raw_value,
                context=f"categories.{category_key}",
            )

            str_display_name: str = WorkstreamsYamlLoader._require_str(
                value=dict_category_raw.get("display_name"),
                context=f"categories.{category_key}.display_name",
            )

            tuple_fill_rgb: tuple[int, int, int] = (
                WorkstreamsYamlLoader._require_rgb_tuple(
                    value=dict_category_raw.get("fill_rgb"),
                    context=f"categories.{category_key}.fill_rgb",
                )
            )
            tuple_border_rgb: tuple[int, int, int] = (
                WorkstreamsYamlLoader._require_rgb_tuple(
                    value=dict_category_raw.get("border_rgb"),
                    context=f"categories.{category_key}.border_rgb",
                )
            )
            tuple_text_rgb: tuple[int, int, int] = (
                WorkstreamsYamlLoader._require_rgb_tuple(
                    value=dict_category_raw.get("text_rgb"),
                    context=f"categories.{category_key}.text_rgb",
                )
            )

            dict_style: CategoryStyle = {
                "display_name": str_display_name,
                "fill_rgb": tuple_fill_rgb,
                "border_rgb": tuple_border_rgb,
                "text_rgb": tuple_text_rgb,
            }
            dict_category_styles[category_key] = dict_style

        # If someone added extra categories, ignore them intentionally.
        return dict_category_styles

    @staticmethod
    def _parse_theme(dict_theme_raw: dict[str, Any]) -> ThemeDefinition:
        dict_theme: ThemeDefinition = {
            "background_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("background_rgb"), "theme.background_rgb"
            ),
            "panel_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("panel_rgb"), "theme.panel_rgb"
            ),
            "panel_border_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("panel_border_rgb"), "theme.panel_border_rgb"
            ),
            "title_text_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("title_text_rgb"), "theme.title_text_rgb"
            ),
            "lane_label_fill_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("lane_label_fill_rgb"), "theme.lane_label_fill_rgb"
            ),
            "lane_label_border_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("lane_label_border_rgb"),
                "theme.lane_label_border_rgb",
            ),
            "lane_label_text_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("lane_label_text_rgb"), "theme.lane_label_text_rgb"
            ),
            "arrow_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("arrow_rgb"), "theme.arrow_rgb"
            ),
            "arrow_line_width_px": WorkstreamsYamlLoader._require_int(
                dict_theme_raw.get("arrow_line_width_px"),
                "theme.arrow_line_width_px",
            ),
            "task_connector_arrow_head_length_px": WorkstreamsYamlLoader._require_int(
                dict_theme_raw.get("task_connector_arrow_head_length_px"),
                "theme.task_connector_arrow_head_length_px",
            ),
            "task_connector_arrow_head_half_height_px": WorkstreamsYamlLoader._require_int(
                dict_theme_raw.get("task_connector_arrow_head_half_height_px"),
                "theme.task_connector_arrow_head_half_height_px",
            ),
            "task_box_outline_width_px": WorkstreamsYamlLoader._require_int(
                dict_theme_raw.get("task_box_outline_width_px"),
                "theme.task_box_outline_width_px",
            ),
            "legend_text_rgb": WorkstreamsYamlLoader._require_rgb_tuple(
                dict_theme_raw.get("legend_text_rgb"), "theme.legend_text_rgb"
            ),
        }
        return dict_theme

    @staticmethod
    def _parse_layout(dict_layout_raw: dict[str, Any]) -> LayoutDefinition:
        # Keeping layout as ints keeps rendering predictable and easy to tune.
        list_required_layout_keys: list[str] = [
            "canvas_width_px",
            "canvas_height_px",
            "margin_left_px",
            "margin_right_px",
            "margin_top_px",
            "margin_bottom_px",
            "title_height_px",
            "panel_padding_px",
            "lane_height_px",
            "lane_gap_px",
            "lane_label_width_px",
            "lane_label_padding_px",
            "task_box_width_px",
            "task_box_height_px",
            "task_box_gap_px",
            "connector_gap_px",
            "arrow_head_length_px",
            "arrow_head_half_height_px",
            "corner_radius_px",
            "legend_height_px",
            "legend_item_gap_px",
            "legend_swatch_size_px",
        ]

        dict_layout: dict[str, int] = {}
        for str_key in list_required_layout_keys:
            int_value: int = WorkstreamsYamlLoader._require_int(
                value=dict_layout_raw.get(str_key),
                context=f"layout.{str_key}",
            )
            dict_layout[str_key] = int_value

        dict_layout_typed: LayoutDefinition = cast(LayoutDefinition, dict_layout)
        return dict_layout_typed

    @staticmethod
    def _parse_typography(dict_typography_raw_untyped: Any) -> TypographyDefinition:
        # Default sizing aims for:
        # - Title: large
        # - Box: medium
        # - Legend: small
        dict_typography_defaults: TypographyDefinition = {
            "title_font_size_px": 72,
            "lane_font_size_px": 34,
            "task_font_size_px": 26,
            "legend_font_size_px": 22,
        }

        if dict_typography_raw_untyped is None:
            return dict_typography_defaults

        if not isinstance(dict_typography_raw_untyped, dict):
            raise ValueError("typography must be a mapping/dict if provided.")

        dict_typography_raw: dict[str, Any] = cast(
            dict[str, Any], dict_typography_raw_untyped
        )

        int_title_font_size_px: int = WorkstreamsYamlLoader._get_int_with_default(
            value=dict_typography_raw.get("title_font_size_px"),
            int_default=dict_typography_defaults["title_font_size_px"],
            context="typography.title_font_size_px",
        )
        int_lane_font_size_px: int = WorkstreamsYamlLoader._get_int_with_default(
            value=dict_typography_raw.get("lane_font_size_px"),
            int_default=dict_typography_defaults["lane_font_size_px"],
            context="typography.lane_font_size_px",
        )
        int_task_font_size_px: int = WorkstreamsYamlLoader._get_int_with_default(
            value=dict_typography_raw.get("task_font_size_px"),
            int_default=dict_typography_defaults["task_font_size_px"],
            context="typography.task_font_size_px",
        )
        int_legend_font_size_px: int = WorkstreamsYamlLoader._get_int_with_default(
            value=dict_typography_raw.get("legend_font_size_px"),
            int_default=dict_typography_defaults["legend_font_size_px"],
            context="typography.legend_font_size_px",
        )

        dict_typography: TypographyDefinition = {
            "title_font_size_px": int_title_font_size_px,
            "lane_font_size_px": int_lane_font_size_px,
            "task_font_size_px": int_task_font_size_px,
            "legend_font_size_px": int_legend_font_size_px,
        }
        return dict_typography

    @staticmethod
    def _get_int_with_default(value: Any, int_default: int, context: str) -> int:
        if value is None:
            return int_default
        if not isinstance(value, int):
            raise ValueError(f"{context} must be an integer if provided.")
        return value

    @staticmethod
    def _parse_legend(
        dict_legend_raw: dict[str, Any],
        dict_category_styles: dict[CategoryKey, CategoryStyle],
    ) -> LegendDefinition:
        list_category_order_raw: list[Any] = WorkstreamsYamlLoader._require_list(
            value=dict_legend_raw.get("category_order"),
            context="legend.category_order",
        )

        list_category_order: list[CategoryKey] = []
        for value_category_key in list_category_order_raw:
            str_category_key: str = WorkstreamsYamlLoader._require_str(
                value=value_category_key,
                context="legend.category_order[]",
            )
            if str_category_key not in dict_category_styles:
                raise ValueError(
                    f"legend.category_order includes '{str_category_key}', but it is not defined in categories. "
                    "Allowed keys are: obvious, untapped, bottleneck, toil."
                )
            list_category_order.append(cast(CategoryKey, str_category_key))

        # Enforce that legend has exactly the 4 categories, no missing items.
        set_expected: set[str] = {"obvious", "untapped", "bottleneck", "toil"}
        set_actual: set[str] = set(list_category_order)
        if set_actual != set_expected:
            raise ValueError(
                "legend.category_order must contain exactly these 4 keys: "
                "obvious, untapped, bottleneck, toil. "
                f"Got: {list_category_order}"
            )

        dict_legend: LegendDefinition = {"list_category_order": list_category_order}
        return dict_legend

    @staticmethod
    def _parse_diagrams(
        list_diagrams_raw: list[Any],
        dict_category_styles: dict[CategoryKey, CategoryStyle],
    ) -> list[DiagramDefinition]:
        list_dict_diagrams: list[DiagramDefinition] = []

        for int_diagram_index, diagram_raw_value in enumerate(list_diagrams_raw):
            dict_diagram_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
                value=diagram_raw_value,
                context=f"diagrams[{int_diagram_index}]",
            )

            str_title: str = WorkstreamsYamlLoader._require_str(
                value=dict_diagram_raw.get("title"),
                context=f"diagrams[{int_diagram_index}].title",
            )
            str_output_filename: str = WorkstreamsYamlLoader._require_str(
                value=dict_diagram_raw.get("output_filename"),
                context=f"diagrams[{int_diagram_index}].output_filename",
            )

            list_lanes_raw: list[Any] = WorkstreamsYamlLoader._require_list(
                value=dict_diagram_raw.get("lanes"),
                context=f"diagrams[{int_diagram_index}].lanes",
            )

            list_dict_lanes: list[LaneDefinition] = []
            for int_lane_index, lane_raw_value in enumerate(list_lanes_raw):
                dict_lane_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
                    value=lane_raw_value,
                    context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}]",
                )

                str_lane_name: str = WorkstreamsYamlLoader._require_str(
                    value=dict_lane_raw.get("lane_name"),
                    context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].lane_name",
                )

                list_tasks_raw: list[Any] = WorkstreamsYamlLoader._require_list(
                    value=dict_lane_raw.get("tasks"),
                    context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].tasks",
                )

                list_dict_tasks: list[TaskDefinition] = []
                for int_task_index, task_raw_value in enumerate(list_tasks_raw):
                    dict_task_raw: dict[str, Any] = WorkstreamsYamlLoader._require_dict(
                        value=task_raw_value,
                        context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].tasks[{int_task_index}]",
                    )

                    str_label: str = WorkstreamsYamlLoader._require_str(
                        value=dict_task_raw.get("label"),
                        context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].tasks[{int_task_index}].label",
                    )
                    str_category: str = WorkstreamsYamlLoader._require_str(
                        value=dict_task_raw.get("category"),
                        context=f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].tasks[{int_task_index}].category",
                    )

                    if str_category not in dict_category_styles:
                        raise ValueError(
                            f"Invalid category '{str_category}' at "
                            f"diagrams[{int_diagram_index}].lanes[{int_lane_index}].tasks[{int_task_index}].category. "
                            "Allowed keys are: obvious, untapped, bottleneck, toil."
                        )

                    dict_task: TaskDefinition = {
                        "label": str_label,
                        "category": cast(CategoryKey, str_category),
                    }
                    list_dict_tasks.append(dict_task)

                dict_lane: LaneDefinition = {
                    "lane_name": str_lane_name,
                    "list_dict_tasks": list_dict_tasks,
                }
                list_dict_lanes.append(dict_lane)

            dict_diagram: DiagramDefinition = {
                "title": str_title,
                "output_filename": str_output_filename,
                "list_dict_lanes": list_dict_lanes,
            }
            list_dict_diagrams.append(dict_diagram)

        return list_dict_diagrams

    @staticmethod
    def _require_dict(value: Any, context: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"{context} must be a mapping/dict.")
        dict_value: dict[str, Any] = cast(dict[str, Any], value)
        return dict_value

    @staticmethod
    def _require_list(value: Any, context: str) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError(f"{context} must be a list.")
        list_value: list[Any] = cast(list[Any], value)
        return list_value

    @staticmethod
    def _require_str(value: Any, context: str) -> str:
        if not isinstance(value, str) or value.strip() == "":
            raise ValueError(f"{context} must be a non-empty string.")
        str_value: str = value
        return str_value

    @staticmethod
    def _require_int(value: Any, context: str) -> int:
        if not isinstance(value, int):
            raise ValueError(f"{context} must be an integer.")
        int_value: int = value
        return int_value

    @staticmethod
    def _require_rgb_tuple(value: Any, context: str) -> tuple[int, int, int]:
        if not isinstance(value, list) or len(value) != 3:
            raise ValueError(
                f"{context} must be a list of 3 integers, like [255, 255, 255]."
            )
        list_rgb_values: list[Any] = value
        list_int_rgb: list[int] = []
        for int_index, value_channel in enumerate(list_rgb_values):
            if not isinstance(value_channel, int):
                raise ValueError(f"{context}[{int_index}] must be an integer.")
            if value_channel < 0 or value_channel > 255:
                raise ValueError(f"{context}[{int_index}] must be between 0 and 255.")
            list_int_rgb.append(value_channel)
        tuple_rgb: tuple[int, int, int] = (
            list_int_rgb[0],
            list_int_rgb[1],
            list_int_rgb[2],
        )
        return tuple_rgb


class WorkstreamDiagramRenderer:
    def __init__(
        self,
        dict_category_styles: dict[CategoryKey, CategoryStyle],
        dict_theme: ThemeDefinition,
        dict_layout: LayoutDefinition,
        dict_typography: TypographyDefinition,
        dict_legend: LegendDefinition,
        str_font_path: str | None,
    ) -> None:
        self.dict_category_styles: dict[CategoryKey, CategoryStyle] = (
            dict_category_styles
        )
        self.dict_theme: ThemeDefinition = dict_theme
        self.dict_layout: LayoutDefinition = dict_layout
        self.dict_typography: TypographyDefinition = dict_typography
        self.dict_legend: LegendDefinition = dict_legend
        self.str_font_path: str | None = str_font_path

        self.font_title: ImageFont.ImageFont = self._load_font(
            font_size_px=self.dict_typography["title_font_size_px"]
        )
        self.font_lane: ImageFont.ImageFont = self._load_font(
            font_size_px=self.dict_typography["lane_font_size_px"]
        )
        self.font_task: ImageFont.ImageFont = self._load_font(
            font_size_px=self.dict_typography["task_font_size_px"]
        )
        self.font_legend: ImageFont.ImageFont = self._load_font(
            font_size_px=self.dict_typography["legend_font_size_px"]
        )

    def render_diagram(
        self,
        dict_diagram_definition: DiagramDefinition,
        output_directory_path: Path,
    ) -> Path:
        int_canvas_width_px: int = self.dict_layout["canvas_width_px"]
        int_canvas_height_px: int = self.dict_layout["canvas_height_px"]

        image_canvas: Image.Image = Image.new(
            "RGB",
            (int_canvas_width_px, int_canvas_height_px),
            self.dict_theme["background_rgb"],
        )
        image_draw: ImageDraw.ImageDraw = ImageDraw.Draw(image_canvas)

        self._draw_title(
            image_draw=image_draw, str_title=dict_diagram_definition["title"]
        )
        self._draw_panel_and_lanes(
            image_draw=image_draw, dict_diagram_definition=dict_diagram_definition
        )

        output_directory_path.mkdir(parents=True, exist_ok=True)
        output_file_path: Path = (
            output_directory_path / dict_diagram_definition["output_filename"]
        )
        image_canvas.save(output_file_path, format="PNG")

        return output_file_path

    def _draw_title(self, image_draw: ImageDraw.ImageDraw, str_title: str) -> None:
        int_canvas_width_px: int = self.dict_layout["canvas_width_px"]
        int_margin_top_px: int = self.dict_layout["margin_top_px"]

        tuple_text_bbox: tuple[int, int, int, int] = image_draw.textbbox(
            (0, 0), str_title, font=self.font_title
        )
        int_text_width_px: int = tuple_text_bbox[2] - tuple_text_bbox[0]

        int_title_x_px: int = int((int_canvas_width_px - int_text_width_px) / 2)
        int_title_y_px: int = int_margin_top_px

        image_draw.text(
            (int_title_x_px, int_title_y_px),
            str_title,
            fill=self.dict_theme["title_text_rgb"],
            font=self.font_title,
        )

    def _draw_panel_and_lanes(
        self,
        image_draw: ImageDraw.ImageDraw,
        dict_diagram_definition: DiagramDefinition,
    ) -> None:
        int_margin_left_px: int = self.dict_layout["margin_left_px"]
        int_margin_right_px: int = self.dict_layout["margin_right_px"]
        int_margin_top_px: int = self.dict_layout["margin_top_px"]
        int_title_height_px: int = self.dict_layout["title_height_px"]
        int_panel_padding_px: int = self.dict_layout["panel_padding_px"]
        int_margin_bottom_px: int = self.dict_layout["margin_bottom_px"]
        int_legend_height_px: int = self.dict_layout["legend_height_px"]

        int_panel_left_px: int = int_margin_left_px
        int_panel_top_px: int = int_margin_top_px + int_title_height_px
        int_panel_right_px: int = (
            self.dict_layout["canvas_width_px"] - int_margin_right_px
        )
        int_panel_bottom_px: int = (
            self.dict_layout["canvas_height_px"] - int_margin_bottom_px
        )

        tuple_panel_rect: tuple[int, int, int, int] = (
            int_panel_left_px,
            int_panel_top_px,
            int_panel_right_px,
            int_panel_bottom_px,
        )

        image_draw.rounded_rectangle(
            tuple_panel_rect,
            radius=self.dict_layout["corner_radius_px"],
            fill=self.dict_theme["panel_rgb"],
            outline=self.dict_theme["panel_border_rgb"],
            width=2,
        )

        int_lanes_area_top_px: int = int_panel_top_px + int_panel_padding_px
        int_lanes_area_bottom_px: int = (
            int_panel_bottom_px - int_panel_padding_px - int_legend_height_px
        )
        int_lanes_area_height_px: int = int_lanes_area_bottom_px - int_lanes_area_top_px

        list_dict_lanes: list[LaneDefinition] = dict_diagram_definition[
            "list_dict_lanes"
        ]
        int_lane_count: int = len(list_dict_lanes)

        int_lane_height_px: int = self.dict_layout["lane_height_px"]
        int_lane_gap_px: int = self.dict_layout["lane_gap_px"]

        int_required_height_px: int = (int_lane_count * int_lane_height_px) + (
            (int_lane_count - 1) * int_lane_gap_px
        )
        if int_required_height_px > int_lanes_area_height_px and int_lane_count > 0:
            int_lane_height_px = int(
                (int_lanes_area_height_px - ((int_lane_count - 1) * int_lane_gap_px))
                / int_lane_count
            )

        int_lane_top_px: int = int_lanes_area_top_px
        for dict_lane_definition in list_dict_lanes:
            self._draw_lane(
                image_draw=image_draw,
                dict_lane_definition=dict_lane_definition,
                int_lane_top_px=int_lane_top_px,
                int_panel_left_px=int_panel_left_px,
                int_panel_right_px=int_panel_right_px,
                int_lane_height_px=int_lane_height_px,
            )
            int_lane_top_px = int_lane_top_px + int_lane_height_px + int_lane_gap_px

        self._draw_legend(
            image_draw=image_draw,
            int_panel_left_px=int_panel_left_px,
            int_panel_right_px=int_panel_right_px,
            int_panel_bottom_px=int_panel_bottom_px,
        )

    def _draw_lane(
        self,
        image_draw: ImageDraw.ImageDraw,
        dict_lane_definition: LaneDefinition,
        int_lane_top_px: int,
        int_panel_left_px: int,
        int_panel_right_px: int,
        int_lane_height_px: int,
    ) -> None:
        int_panel_padding_px: int = self.dict_layout["panel_padding_px"]
        int_lane_label_width_px: int = self.dict_layout["lane_label_width_px"]
        int_lane_label_padding_px: int = self.dict_layout["lane_label_padding_px"]
        int_corner_radius_px: int = self.dict_layout["corner_radius_px"]

        int_task_box_width_px: int = self.dict_layout["task_box_width_px"]
        int_task_box_height_px: int = self.dict_layout["task_box_height_px"]
        int_task_box_gap_px: int = self.dict_layout["task_box_gap_px"]
        int_connector_gap_px: int = self.dict_layout["connector_gap_px"]

        int_arrow_head_length_px: int = self.dict_layout["arrow_head_length_px"]
        int_arrow_head_half_height_px: int = self.dict_layout[
            "arrow_head_half_height_px"
        ]
        int_task_connector_arrow_head_length_px: int = self.dict_theme[
            "task_connector_arrow_head_length_px"
        ]
        int_task_connector_arrow_head_half_height_px: int = self.dict_theme[
            "task_connector_arrow_head_half_height_px"
        ]

        int_lane_left_px: int = int_panel_left_px + int_panel_padding_px
        int_lane_right_px: int = int_panel_right_px - int_panel_padding_px
        int_lane_bottom_px: int = int_lane_top_px + int_lane_height_px
        int_lane_center_y_px: int = int(int_lane_top_px + (int_lane_height_px / 2))

        int_label_left_px: int = int_lane_left_px
        int_label_right_px: int = int_label_left_px + int_lane_label_width_px

        tuple_label_rect: tuple[int, int, int, int] = (
            int_label_left_px,
            int_lane_top_px,
            int_label_right_px,
            int_lane_bottom_px,
        )

        image_draw.rounded_rectangle(
            tuple_label_rect,
            radius=int_corner_radius_px,
            fill=self.dict_theme["lane_label_fill_rgb"],
            outline=self.dict_theme["lane_label_border_rgb"],
            width=2,
        )

        str_lane_name: str = dict_lane_definition["lane_name"]
        list_str_lane_lines: list[str] = self._wrap_text_to_width(
            image_draw=image_draw,
            str_text=str_lane_name,
            font=self.font_lane,
            int_max_width_px=int_lane_label_width_px - (2 * int_lane_label_padding_px),
        )
        self._draw_centered_multiline_text(
            image_draw=image_draw,
            list_str_lines=list_str_lane_lines,
            font=self.font_lane,
            tuple_rect=tuple_label_rect,
            tuple_text_rgb=self.dict_theme["lane_label_text_rgb"],
            int_line_gap_px=6,
        )

        list_dict_tasks: list[TaskDefinition] = dict_lane_definition["list_dict_tasks"]
        int_task_count: int = len(list_dict_tasks)

        int_tasks_area_left_px: int = int_label_right_px + int_connector_gap_px
        int_tasks_area_right_px: int = int_lane_right_px - int_arrow_head_length_px - 10
        int_tasks_area_width_px: int = int_tasks_area_right_px - int_tasks_area_left_px

        int_needed_task_width_px: int = (int_task_count * int_task_box_width_px) + (
            (int_task_count - 1) * int_task_box_gap_px
        )
        if int_needed_task_width_px > int_tasks_area_width_px and int_task_count > 0:
            int_task_box_width_px = int(
                (int_tasks_area_width_px - ((int_task_count - 1) * int_task_box_gap_px))
                / int_task_count
            )

        int_task_top_px: int = int(int_lane_center_y_px - (int_task_box_height_px / 2))
        int_current_task_left_px: int = int_tasks_area_left_px

        int_prev_task_right_px: int | None = None
        int_prev_task_center_y_px: int | None = None

        for dict_task_definition in list_dict_tasks:
            tuple_task_rect: tuple[int, int, int, int] = (
                int_current_task_left_px,
                int_task_top_px,
                int_current_task_left_px + int_task_box_width_px,
                int_task_top_px + int_task_box_height_px,
            )

            self._draw_task_box(
                image_draw=image_draw,
                dict_task_definition=dict_task_definition,
                tuple_task_rect=tuple_task_rect,
            )

            int_task_center_y_px: int = int(
                tuple_task_rect[1] + ((tuple_task_rect[3] - tuple_task_rect[1]) / 2)
            )

            if (
                int_prev_task_right_px is not None
                and int_prev_task_center_y_px is not None
            ):
                int_line_start_x_px: int = int_prev_task_right_px + 6
                int_line_end_x_px: int = tuple_task_rect[0] - 6
                self._draw_simple_arrow(
                    image_draw=image_draw,
                    int_start_x_px=int_line_start_x_px,
                    int_start_y_px=int_prev_task_center_y_px,
                    int_end_x_px=int_line_end_x_px,
                    int_end_y_px=int_task_center_y_px,
                    int_head_length_px=int_task_connector_arrow_head_length_px,
                    int_head_half_height_px=int_task_connector_arrow_head_half_height_px,
                )

            int_prev_task_right_px = tuple_task_rect[2]
            int_prev_task_center_y_px = int_task_center_y_px

            int_current_task_left_px = (
                int_current_task_left_px + int_task_box_width_px + int_task_box_gap_px
            )

        int_final_arrow_start_x_px: int = int_tasks_area_right_px
        int_final_arrow_end_x_px: int = int_lane_right_px
        self._draw_simple_arrow(
            image_draw=image_draw,
            int_start_x_px=int_final_arrow_start_x_px,
            int_start_y_px=int_lane_center_y_px,
            int_end_x_px=int_final_arrow_end_x_px,
            int_end_y_px=int_lane_center_y_px,
            int_head_length_px=int_arrow_head_length_px,
            int_head_half_height_px=int_arrow_head_half_height_px,
        )

    def _draw_task_box(
        self,
        image_draw: ImageDraw.ImageDraw,
        dict_task_definition: TaskDefinition,
        tuple_task_rect: tuple[int, int, int, int],
    ) -> None:
        int_corner_radius_px: int = self.dict_layout["corner_radius_px"]

        str_task_label: str = dict_task_definition["label"]
        category_key: CategoryKey = dict_task_definition["category"]
        dict_style: CategoryStyle = self.dict_category_styles[category_key]

        image_draw.rounded_rectangle(
            tuple_task_rect,
            radius=int_corner_radius_px,
            fill=dict_style["fill_rgb"],
            outline=dict_style["border_rgb"],
            width=self.dict_theme["task_box_outline_width_px"],
        )

        int_text_padding_px: int = 14
        int_max_text_width_px: int = (tuple_task_rect[2] - tuple_task_rect[0]) - (
            2 * int_text_padding_px
        )

        list_str_task_lines: list[str] = self._wrap_text_to_width(
            image_draw=image_draw,
            str_text=str_task_label,
            font=self.font_task,
            int_max_width_px=int_max_text_width_px,
        )

        self._draw_centered_multiline_text(
            image_draw=image_draw,
            list_str_lines=list_str_task_lines,
            font=self.font_task,
            tuple_rect=tuple_task_rect,
            tuple_text_rgb=dict_style["text_rgb"],
            int_line_gap_px=4,
        )

    def _draw_legend(
        self,
        image_draw: ImageDraw.ImageDraw,
        int_panel_left_px: int,
        int_panel_right_px: int,
        int_panel_bottom_px: int,
    ) -> None:
        int_panel_padding_px: int = self.dict_layout["panel_padding_px"]
        int_legend_height_px: int = self.dict_layout["legend_height_px"]
        int_legend_item_gap_px: int = self.dict_layout["legend_item_gap_px"]
        int_legend_swatch_size_px: int = self.dict_layout["legend_swatch_size_px"]
        int_corner_radius_px: int = self.dict_layout["corner_radius_px"]

        int_legend_top_px: int = (
            int_panel_bottom_px - int_panel_padding_px - int_legend_height_px
        )
        int_legend_bottom_px: int = int_panel_bottom_px - int_panel_padding_px
        int_legend_left_px: int = int_panel_left_px + int_panel_padding_px
        int_legend_right_px: int = int_panel_right_px - int_panel_padding_px

        image_draw.line(
            [
                (int_legend_left_px, int_legend_top_px),
                (int_legend_right_px, int_legend_top_px),
            ],
            fill=self.dict_theme["panel_border_rgb"],
            width=2,
        )

        list_category_order: list[CategoryKey] = self.dict_legend["list_category_order"]

        int_total_width_px: int = 0
        list_int_item_widths_px: list[int] = []
        for category_key in list_category_order:
            dict_style: CategoryStyle = self.dict_category_styles[category_key]
            str_label: str = dict_style["display_name"]
            tuple_text_bbox: tuple[int, int, int, int] = image_draw.textbbox(
                (0, 0), str_label, font=self.font_legend
            )
            int_text_width_px: int = tuple_text_bbox[2] - tuple_text_bbox[0]
            int_item_width_px: int = int_legend_swatch_size_px + 10 + int_text_width_px
            list_int_item_widths_px.append(int_item_width_px)
            int_total_width_px = int_total_width_px + int_item_width_px

        int_total_width_px = int_total_width_px + (
            int_legend_item_gap_px * (len(list_category_order) - 1)
        )

        int_legend_area_width_px: int = int_legend_right_px - int_legend_left_px
        int_start_x_px: int = int(
            int_legend_left_px + ((int_legend_area_width_px - int_total_width_px) / 2)
        )
        int_center_y_px: int = int(
            int_legend_top_px + ((int_legend_bottom_px - int_legend_top_px) / 2)
        )

        int_current_x_px: int = int_start_x_px
        for int_index, category_key in enumerate(list_category_order):
            dict_style = self.dict_category_styles[category_key]
            str_label = dict_style["display_name"]

            int_swatch_left_px: int = int_current_x_px
            int_swatch_top_px: int = int_center_y_px - int(
                int_legend_swatch_size_px / 2
            )
            int_swatch_right_px: int = int_swatch_left_px + int_legend_swatch_size_px
            int_swatch_bottom_px: int = int_swatch_top_px + int_legend_swatch_size_px

            tuple_swatch_rect: tuple[int, int, int, int] = (
                int_swatch_left_px,
                int_swatch_top_px,
                int_swatch_right_px,
                int_swatch_bottom_px,
            )

            image_draw.rounded_rectangle(
                tuple_swatch_rect,
                radius=int_corner_radius_px,
                fill=dict_style["fill_rgb"],
                outline=dict_style["border_rgb"],
                width=2,
            )

            tuple_text_bbox = image_draw.textbbox(
                (0, 0), str_label, font=self.font_legend
            )
            int_text_width_px: int = tuple_text_bbox[2] - tuple_text_bbox[0]
            int_text_height_px: int = tuple_text_bbox[3] - tuple_text_bbox[1]

            int_text_x_px: int = int_swatch_right_px + 10
            int_text_y_px: int = int_center_y_px - int(int_text_height_px / 2)

            image_draw.text(
                (int_text_x_px, int_text_y_px),
                str_label,
                fill=self.dict_theme["legend_text_rgb"],
                font=self.font_legend,
            )

            int_current_x_px = (
                int_current_x_px
                + list_int_item_widths_px[int_index]
                + int_legend_item_gap_px
            )

    def _draw_simple_arrow(
        self,
        image_draw: ImageDraw.ImageDraw,
        int_start_x_px: int,
        int_start_y_px: int,
        int_end_x_px: int,
        int_end_y_px: int,
        int_head_length_px: int,
        int_head_half_height_px: int,
    ) -> None:
        image_draw.line(
            [
                (int_start_x_px, int_start_y_px),
                (int_end_x_px - int_head_length_px, int_end_y_px),
            ],
            fill=self.dict_theme["arrow_rgb"],
            width=self.dict_theme["arrow_line_width_px"],
        )

        list_tuple_triangle_points: list[tuple[int, int]] = [
            (int_end_x_px - int_head_length_px, int_end_y_px - int_head_half_height_px),
            (int_end_x_px - int_head_length_px, int_end_y_px + int_head_half_height_px),
            (int_end_x_px, int_end_y_px),
        ]
        image_draw.polygon(
            list_tuple_triangle_points, fill=self.dict_theme["arrow_rgb"]
        )

    def _wrap_text_to_width(
        self,
        image_draw: ImageDraw.ImageDraw,
        str_text: str,
        font: ImageFont.ImageFont,
        int_max_width_px: int,
    ) -> list[str]:
        list_str_words: list[str] = str_text.split()
        list_str_lines: list[str] = []
        str_current_line: str = ""

        for str_word in list_str_words:
            if str_current_line == "":
                str_candidate_line: str = str_word
            else:
                str_candidate_line = f"{str_current_line} {str_word}"

            tuple_candidate_bbox: tuple[int, int, int, int] = image_draw.textbbox(
                (0, 0), str_candidate_line, font=font
            )
            int_candidate_width_px: int = (
                tuple_candidate_bbox[2] - tuple_candidate_bbox[0]
            )

            if int_candidate_width_px <= int_max_width_px:
                str_current_line = str_candidate_line
            else:
                if str_current_line != "":
                    list_str_lines.append(str_current_line)
                    str_current_line = str_word
                else:
                    list_str_lines.append(str_word)
                    str_current_line = ""

        if str_current_line != "":
            list_str_lines.append(str_current_line)

        return list_str_lines

    def _draw_centered_multiline_text(
        self,
        image_draw: ImageDraw.ImageDraw,
        list_str_lines: list[str],
        font: ImageFont.ImageFont,
        tuple_rect: tuple[int, int, int, int],
        tuple_text_rgb: tuple[int, int, int],
        int_line_gap_px: int,
    ) -> None:
        int_rect_left_px: int = tuple_rect[0]
        int_rect_top_px: int = tuple_rect[1]
        int_rect_right_px: int = tuple_rect[2]
        int_rect_bottom_px: int = tuple_rect[3]

        int_rect_width_px: int = int_rect_right_px - int_rect_left_px
        int_rect_height_px: int = int_rect_bottom_px - int_rect_top_px

        list_int_line_heights_px: list[int] = []
        list_int_line_widths_px: list[int] = []

        for str_line in list_str_lines:
            tuple_line_bbox: tuple[int, int, int, int] = image_draw.textbbox(
                (0, 0), str_line, font=font
            )
            int_line_width_px: int = tuple_line_bbox[2] - tuple_line_bbox[0]
            int_line_height_px: int = tuple_line_bbox[3] - tuple_line_bbox[1]
            list_int_line_widths_px.append(int_line_width_px)
            list_int_line_heights_px.append(int_line_height_px)

        int_total_text_height_px: int = 0
        for int_line_height_px in list_int_line_heights_px:
            int_total_text_height_px = int_total_text_height_px + int_line_height_px
        if len(list_str_lines) > 1:
            int_total_text_height_px = int_total_text_height_px + (
                int_line_gap_px * (len(list_str_lines) - 1)
            )

        int_start_y_px: int = int_rect_top_px + int(
            (int_rect_height_px - int_total_text_height_px) / 2
        )

        int_current_y_px: int = int_start_y_px
        for int_line_index, str_line in enumerate(list_str_lines):
            int_line_width_px = list_int_line_widths_px[int_line_index]
            int_line_height_px = list_int_line_heights_px[int_line_index]

            int_text_x_px: int = int_rect_left_px + int(
                (int_rect_width_px - int_line_width_px) / 2
            )
            image_draw.text(
                (int_text_x_px, int_current_y_px),
                str_line,
                fill=tuple_text_rgb,
                font=font,
            )
            int_current_y_px = int_current_y_px + int_line_height_px + int_line_gap_px

    def _load_font(self, font_size_px: int) -> ImageFont.ImageFont:
        if self.str_font_path is not None:
            path_font_file: Path = Path(self.str_font_path)
            if path_font_file.exists():
                font_loaded: ImageFont.ImageFont = ImageFont.truetype(
                    str(path_font_file), font_size_px
                )
                return font_loaded

        list_str_fallback_paths: list[str] = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Helvetica.ttf",
            "/Library/Fonts/Arial.ttf",
            "/Library/Fonts/Helvetica.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "C:\\Windows\\Fonts\\arial.ttf",
            "C:\\Windows\\Fonts\\segoeui.ttf",
        ]

        for str_candidate_path in list_str_fallback_paths:
            path_candidate_file: Path = Path(str_candidate_path)
            if path_candidate_file.exists():
                font_loaded: ImageFont.ImageFont = ImageFont.truetype(
                    str(path_candidate_file), font_size_px
                )
                return font_loaded

        list_str_fallback_names: list[str] = [
            "DejaVuSans.ttf",
            "Arial.ttf",
        ]
        for str_candidate_name in list_str_fallback_names:
            try:
                font_loaded = ImageFont.truetype(str_candidate_name, font_size_px)
                return font_loaded
            except OSError:
                continue

        font_default: ImageFont.ImageFont = ImageFont.load_default()
        return font_default


class WorkstreamDiagramProgram:
    @staticmethod
    def run() -> None:
        args: argparse.Namespace = WorkstreamDiagramProgram._parse_args()

        path_yaml_file: Path = Path(args.config).resolve()
        dict_config: WorkstreamsConfig = WorkstreamsYamlLoader.load_config_from_yaml(
            path_yaml_file=path_yaml_file
        )

        path_output_directory: Path = (
            path_yaml_file.parent / dict_config["output_directory"]
        ).resolve()

        # Leaving font path as None by default keeps the script portable.
        str_font_path: str | None = None

        renderer: WorkstreamDiagramRenderer = WorkstreamDiagramRenderer(
            dict_category_styles=dict_config["dict_category_styles"],
            dict_theme=dict_config["dict_theme"],
            dict_layout=dict_config["dict_layout"],
            dict_typography=dict_config["dict_typography"],
            dict_legend=dict_config["dict_legend"],
            str_font_path=str_font_path,
        )

        list_output_files: list[Path] = []
        for dict_diagram_definition in dict_config["list_dict_diagrams"]:
            path_output_file: Path = renderer.render_diagram(
                dict_diagram_definition=dict_diagram_definition,
                output_directory_path=path_output_directory,
            )
            list_output_files.append(path_output_file)

        for path_output_file in list_output_files:
            print(f"Wrote: {path_output_file}")

        print("Done.")
        return None

    @staticmethod
    def _parse_args() -> argparse.Namespace:
        parser: argparse.ArgumentParser = argparse.ArgumentParser(
            description="Generate workstream diagrams from YAML."
        )
        path_default_yaml_file: Path = (
            Path(__file__).resolve().parent / "workstreams.yaml"
        )

        parser.add_argument(
            "--config",
            type=str,
            default=str(path_default_yaml_file),
            help="Path to workstreams.yaml. Defaults to workstreams.yaml next to this script.",
        )

        args: argparse.Namespace = parser.parse_args()
        return args


if __name__ == "__main__":
    WorkstreamDiagramProgram.run()
