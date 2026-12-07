# Conditioning a frozen renderer on an executed event

The cooker stays at the same image location, and its coil is visible. The early and late rules ask for cooling in frames 607–622 and 631–646. In the two fitted executions, the event actually occurs at frames 615 and 639. This example rebuilds the local surface condition for those executions. It also reads the visible event from measurements of four previously generated videos in the seed-73 clock-exchange experiment. All frame numbers are zero-based at 24 Hz.

From the repository root:

```bash
python -m examples.render.replay
python -m examples.render.replay --save-gate kitchen-gates.npz
python -m unittest examples.render.test_condition
```

| Motion | Fitted falling edge | Matched H3 | H3 with the other clock |
|---|---:|---:|---:|
| Early | 615 | 615 | 639 |
| Late | 639 | 639 | 618 |

Within each row, the matched and swapped films share the simulated motion, geometry proxy, prompt, sampling seed, prefix and mask. Exchanging the clock changes the hot/cold donor on 30 of the 124 conditioned space-time patches. The swapped H3 film satisfies the other rule's **visible cooling window** in each case. A video of the coil alone provides limited evidence about knob angle or hand contact.

## From measured state to a condition

1. At each frame, rasterize the calibrated surface and compare it against its initial visible footprint. `visible_patch_support` keeps a 32×32 patch if it intersects the footprint and no geometry in the patch has changed. An occluded footprint releases all patches for that frame.
2. The final 124-frame Mundo/H3 chunk starts at frame 540 and inherits frames 540–573. Its 37 latent groups follow the H3 17-frame packet schedule. `compile_surface_clocks` leaves the inherited groups and any group containing either fitted falling edge free of new clamps. Intersecting patch availability over both motions and every frame in a group yields one common mask. Frames 613–616 and 638–641 contain the two edges. Their appearance remains for H3 to generate.
3. Paint each supported emitter on the first photo to make a hot reference and use the original unlit photo for the cold reference. Encode each as a constant 124-frame clip with the same frozen H3 VAE. At each selected cell, use the state measured during execution to choose the donor. Keep all other video and audio conditions from the existing continuation.
4. Evaluate the finished RGB independently. For this camera the observer counts warm pixels in a calibrated burner crop, using R > 85, R − G > 35, and R − B > 35 on uint8 RGB. A frame with at least 32 such pixels is hot. Starting at frame 568, the registered visible predicate requires an initially hot surface, a single falling edge inside the requested window and continued cooling through frame 663.

## Mundo integration

The offline replay uses NumPy. For sampling, use the caller's configured Mundo/H3 environment, loaded VAE, prepared chunk, inherited video/audio conditioning and seeded initial noise. The example below shows the call site inside the final-chunk worker. The caller prepares two uint8 RGB arrays with the same camera and resolution. For a distributed run each rank needs the same donor tensors and gate.

```python
import numpy as np
from mundo.render import sampler
from st_cwm.render_condition import condition_mundo_carry, encode_mundo_reference

# Inputs from Mundo's prepared continuation:
# previous_state, video_vae, audio_vae, device, prepared_chunk,
# initial_video_noise and initial_audio_noise.
carry = sampler.carry_over(previous_state, video_vae, audio_vae, device)
hot = encode_mundo_reference(video_vae, hot_rgb, device)
cold = encode_mundo_reference(video_vae, cold_rgb, device)
with np.load("kitchen-gates.npz") as gates:
    sampling_args = condition_mundo_carry(carry, gates["spatial"], gates["early"], hot, cold)
video, audio = sampler.sample(prepared_chunk, initial_video_noise, initial_audio_noise,
                              32, **sampling_args)
```

The adapter writes into `input_video_latents` and sets the corresponding entries of `video_denoise_mask` to false. A 32-pixel transformer patch covers 2×2 locations in the VAE grid. This allows the upstream sampler to carry the selected values through denoising. The current adapter handles a 124-frame continuation, an inherited 34-frame prefix and a fixed calibrated surface. The example's measured fixture contains compact per-frame patch visibility runs, fitted thermal edges, requested windows, and warm-pixel counts from the four video suffixes. Each measurement record identifies its source film by SHA-256. The offline command replays these measurements. Generating new films requires the upstream model, corresponding scene and video condition assets. [Mundo at the experimental revision](https://github.com/Luo-Yihang/Mundo/tree/a0ff987ad7ce19dcdb70762a65f6069d2f52cf84)
