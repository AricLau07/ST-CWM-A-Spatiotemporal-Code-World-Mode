"""Compile a measured surface clock into Mundo/H3 continuation conditions.

The geometry functions use binary pixel masks and a 32-pixel transformer patch.
The optional torch adapter works on Mundo's finer VAE grid. NumPy replay uses
the same temporal grouping and spatial support as the paired stove experiment.
"""

import numpy as np


def _bool_array(value, ndim, name):
    array = np.asarray(value)
    if array.dtype != np.bool_ or array.ndim != ndim:
        raise ValueError(f"{name} must be a {ndim}-dimensional boolean array")
    return array


def visible_patch_support(initial_surface, visible_surface, changed_geometry, patch_size=32):
    """Select wholly stationary patches touching the fully visible reference surface.

    The three inputs are co-registered HxW masks. changed_geometry is the
    pixelwise difference between the current and initial geometry-only proxies.
    The paper's conservative fixed-camera rule releases the entire surface
    whenever its visible footprint changes.
    """
    initial = _bool_array(initial_surface, 2, "initial_surface")
    visible = _bool_array(visible_surface, 2, "visible_surface")
    changed = _bool_array(changed_geometry, 2, "changed_geometry")
    if visible.shape != initial.shape or changed.shape != initial.shape:
        raise ValueError("All masks must use the same camera grid")
    h, w = initial.shape
    if patch_size <= 0 or min(h, w) == 0 or h % patch_size or w % patch_size:
        raise ValueError("Image dimensions must be positive multiples of patch_size")
    grid = (h // patch_size, patch_size, w // patch_size, patch_size)
    if not np.array_equal(visible, initial):
        return np.zeros((grid[0], grid[2]), dtype=bool)
    return initial.reshape(grid).any(axis=(1, 3)) & ~changed.reshape(grid).any(axis=(1, 3))


def h3_frame_groups():
    """Inclusive chunk-local bounds for the 37 time latents of a 124-frame H3 chunk."""
    groups = []
    for packet in range(0, 124, 17):
        for start, end in ((0, 0), (1, 4), (5, 8), (9, 12), (13, 16)):
            if packet + start < 124:
                groups.append((packet + start, min(packet + end, 123)))
    return groups


def compile_surface_clocks(clocks, visible_cells):
    """Build a common intervention mask and per-branch states for a continuation.

    clocks is [branches,124] and visible_cells is [branches,124,rows,cols].
    Mask out the 34 inherited frames and every group containing a transition
    in any branch, including a transition at the first frame of a group.
    """
    clocks = _bool_array(clocks, 2, "clocks")
    cells = _bool_array(visible_cells, 4, "visible_cells")
    if clocks.shape[0] == 0 or clocks.shape[1] != 124 or clocks.shape != cells.shape[:2]:
        raise ValueError("Expected matching branches of 124 frames")
    if min(cells.shape[2:]) == 0:
        raise ValueError("The spatial grid must be nonempty")
    transitions = np.zeros(124, dtype=bool)
    transitions[1:] = (clocks[:, 1:] != clocks[:, :-1]).any(axis=0)
    groups = h3_frame_groups()
    gate = np.zeros((len(groups), *cells.shape[2:]), dtype=bool)
    phases = np.zeros((clocks.shape[0], len(groups)), dtype=bool)
    for k, (start, end) in enumerate(groups):
        if start < 34 or transitions[start:end + 1].any():
            continue
        gate[k] = cells[:, start:end + 1].all(axis=(0, 1))
        phases[:, k] = clocks[:, start]
    return gate, phases


def encode_mundo_reference(vae, image_rgb, device):
    """Encode one constant reference with the caller's frozen Mundo video VAE."""
    import torch
    from mundo.render.conditions import pixels

    image = np.asarray(image_rgb)
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("Expected an HxWx3 uint8 RGB reference photo")
    clip = torch.from_numpy(np.repeat(image[None], 124, axis=0))
    with torch.inference_mode():
        return vae.encode(pixels(clip).to(device=device, dtype=torch.float16)).float()


def condition_mundo_carry(carry, gate, phase, hot_latents, cold_latents):
    """Return kwargs for mundo.render.sampler.sample with measured cells clamped.

    carry is the mapping from Mundo's sampler.carry_over. A True value in
    video_denoise_mask means the sampler can change that location. Each
    transformer patch covers 2x2 spatial locations on the video VAE grid.
    """
    import torch

    support = _bool_array(gate, 3, "gate")
    state = _bool_array(phase, 1, "phase")
    if support.shape[0] != 37 or state.shape != (37,) or support[:10].any():
        raise ValueError("Expected 37 groups with the 10 inherited groups released")
    target = carry["input_video_latents"]
    regenerate = carry["video_denoise_mask"]
    nt, ny, nx = support.shape
    if target.ndim != 5 or target.shape[2:] != (nt, 2 * ny, 2 * nx):
        raise ValueError("The H3 VAE grid must have two cells per patch on each spatial axis")
    if hot_latents.shape != target.shape or cold_latents.shape != target.shape:
        raise ValueError("VAE donor shapes must match the inherited video latents")
    if regenerate.dtype != torch.bool or regenerate.ndim != 5:
        raise ValueError("Expected a boolean BxCxTxHxW H3 denoise mask")
    if any(size not in (1, actual) for size, actual in zip(regenerate.shape, target.shape)):
        raise ValueError("Denoise mask dimensions must match or broadcast to the video latents")
    fixed = torch.as_tensor(support, device=target.device)
    fixed = fixed.repeat_interleave(2, dim=-2).repeat_interleave(2, dim=-1)[None, None]
    if (fixed & ~regenerate).any().item():
        raise ValueError("The new gate would overwrite a previously fixed H3 cell")
    clock = torch.as_tensor(state, device=target.device)[None, None, :, None, None]
    donor = torch.where(clock, hot_latents.to(target), cold_latents.to(target))
    return {
        **carry,
        "input_video_latents": torch.where(fixed, donor, target),
        "video_denoise_mask": regenerate & ~fixed,
    }


def warm_pixels(burner_crop_rgb):
    """Count warm pixels in an RGB crop of the calibrated fixed-camera burner."""
    rgb = np.asarray(burner_crop_rgb)
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8 or rgb.size == 0:
        raise ValueError("Expected a nonempty uint8 RGB crop")
    red, green, blue = np.moveaxis(rgb.astype(np.int16), -1, 0)
    return int(((red > 85) & (red - green > 35) & (red - blue > 35)).sum())


def cooling_frame(counts, first_frame, threshold=32):
    """Find the sole hot-to-cold edge followed by persistent cooling in a full ROI trace.

    The input begins at the evaluation start and must cover the complete suffix.
    A re-lit surface or an initially cold surface has no persistent falling edge.
    """
    counts = np.asarray(counts)
    if (counts.ndim != 1 or counts.size < 2 or counts.dtype.kind not in 'ui'
            or (counts < 0).any() or threshold < 1):
        raise ValueError("Expected two or more nonnegative integer warm-pixel counts")
    hot = counts >= threshold
    edges = np.flatnonzero(hot[1:] != hot[:-1]) + 1
    if hot[0] and len(edges) == 1:
        return first_frame + int(edges[0])
    return None
