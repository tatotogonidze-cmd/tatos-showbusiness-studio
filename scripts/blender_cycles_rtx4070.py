"""Blender 5.2 / Cycles render preset for an NVIDIA RTX 4070 (OptiX), 2560x1440 @ 60 FPS.

Render a saved scene, continuing after frames that already exist:

    blender -b scene.blend -P scripts/blender_cycles_rtx4070.py -- --out frames_final

Only apply the settings (from Blender's Python console or another script):

    from blender_cycles_rtx4070 import apply_preset
    apply_preset(bpy.context.scene)

Finished PNG frames are never overwritten or deleted. To pause cleanly after the
current frame, create an empty file named STOP in the output folder; remove it and
run the same command again to continue.
"""
import argparse
import os
import sys
import time

import bpy

MIN_FRAME_BYTES = 100_000  # smaller PNGs count as interrupted writes and are rendered again


def use_optix_only():
    """Enable OptiX devices and disable everything else (CPU, CUDA)."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "OPTIX"
    names = [dev.name for dev in prefs.devices if dev.use]
    if not names:
        raise RuntimeError("No OptiX device found: check the NVIDIA driver")
    return names


def apply_preset(scene):
    names = use_optix_only()
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device = "GPU"
    cycles.samples = 64
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = 0.015
    cycles.max_bounces = 8
    cycles.use_denoising = True
    cycles.denoiser = "OPTIX"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    render = scene.render
    render.use_persistent_data = True
    render.resolution_x, render.resolution_y, render.resolution_percentage = 2560, 1440, 100
    render.fps, render.fps_base = 60, 1.0
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    return names


def frame_path(out, frame):
    return os.path.join(out, f"f_{frame:04d}.png")


def is_done(path):
    return os.path.exists(path) and os.path.getsize(path) >= MIN_FRAME_BYTES


def render_missing(scene, out):
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    todo = [f for f in range(scene.frame_start, scene.frame_end + 1) if not is_done(frame_path(out, f))]
    print(f"{len(todo)} frames to render", flush=True)
    for frame in todo:
        if os.path.exists(os.path.join(out, "STOP")):
            print("STOP file found, paused", flush=True)
            return
        started = time.time()
        scene.frame_set(frame)
        scene.render.filepath = frame_path(out, frame)
        bpy.ops.render.render(write_still=True)
        print(f"frame {frame}: {time.time() - started:.1f}s", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="folder for the PNG frames")
    args = parser.parse_args(argv)
    scene = bpy.context.scene
    print("OptiX devices:", apply_preset(scene), flush=True)
    render_missing(scene, args.out)


if __name__ == "__main__":
    main()
