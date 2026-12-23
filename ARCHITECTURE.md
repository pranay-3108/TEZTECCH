# Architecture and fixed-product rules

## Product contract

The operator supplies exactly two things:

- a ZIP archive that contains one or more videos;
- the editable message for the upper announcement box.

Everything else is fixed in the template asset and settings. The operator cannot change the template, logo, footer, presenter, colours, video area geometry, output dimensions, frame rate or export format from the UI.

## Request lifecycle

```text
ZIP upload
   |
   v
archive_importer  -- safe extraction, reject traversal and symlinks
   |
   v
video_probe       -- discover supported video files, inspect duration/audio/size
   |
   v
message_renderer  -- draw the edited message into a copy of the clean fixed template
   |
   v
video_renderer    -- aspect-fit the selected video in the centre + keep source audio
   |
   v
exporter          -- return the finished MP4 to the browser
```

## Plugin boundaries

Plugins are small Python classes and are registered by name in `app.py` using `core.plugin_manager.PluginManager`. This allows a future feature such as subtitles, a second template, cloud storage or batch queues to be added as a separate plugin without putting that logic into the existing plugins.

## Fixed video geometry

The supplied template is 948 x 1659. The central video placement is specified once in `core/settings.py` as `VIDEO_BOX`. FFmpeg uses `force_original_aspect_ratio=decrease` and transparent padding, so portrait, square and landscape video are all contained in the same central space without stretching or cropping the source picture. The background template fills the remaining space.

## Text fitting

The UI exposes one multiline message field. The message renderer wraps the message, retains the yellow-first-two-lines / white-rest treatment, and reduces font size within a fixed range to keep it inside the same upper frame. If it cannot fit, it asks the operator to shorten the message instead of changing the design.
