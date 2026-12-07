# Mundo integration and attribution

The paper uses the visual real-to-sim-to-real pipeline from *Mundo: Towards Customizable World Models* (Luo et al., 2026). Mundo constructs or drives an executable scene, obtains a geometry proxy and uses its LoRA with MiniMax H3 to generate video. The method released here adds grounded temporal rule evaluation, measured event conditions and verification against evidence at each stage. [Mundo paper](https://arxiv.org/abs/2611.37932) · [Upstream implementation and examples](https://github.com/Luo-Yihang/Mundo/tree/a0ff987ad7ce19dcdb70762a65f6069d2f52cf84)

| Component from the paper runs | Revision | Upstream source |
|---|---|---|
| Mundo code | `a0ff987ad7ce19dcdb70762a65f6069d2f52cf84` | [Source tree](https://github.com/Luo-Yihang/Mundo/tree/a0ff987ad7ce19dcdb70762a65f6069d2f52cf84) · [Apache-2.0 license](https://github.com/Luo-Yihang/Mundo/blob/a0ff987ad7ce19dcdb70762a65f6069d2f52cf84/LICENSE) |
| Mundo LoRA | `cca93526cec394aac8270d16aaa6b15ed058acf5` | [Luo-Yihang/Mundo checkpoint and model card](https://huggingface.co/Luo-Yihang/Mundo/tree/cca93526cec394aac8270d16aaa6b15ed058acf5) · [Upstream downloader](https://github.com/Luo-Yihang/Mundo/blob/a0ff987ad7ce19dcdb70762a65f6069d2f52cf84/scripts/download_weights.sh) |
| H3 base weights packaged by Comfy-Org | `4b53a35191437de05370da548e59aeabe2a5a09a` | [Checkpoint files](https://huggingface.co/Comfy-Org/MiniMax-H3/tree/4b53a35191437de05370da548e59aeabe2a5a09a) · [Original MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) |

## Using the adapter in a sampling job

1. Set up the pinned Mundo checkout in a separate GPU environment according to its README, then obtain the corresponding H3 weights and LoRA from the upstream repositories. The CPU examples here use only this checkout's data.
2. Prepare the first RGB image, calibrated geometry proxy, camera and generic appearance prompt through Mundo. A continuation uses inherited video and audio state. The paper's kitchen experiment shares the previous chunk, selected actions and noise for the matched/swapped comparison.
3. Supply the ST-CWM adapter with calibrated hot/cold references, the measured clock and the visible surface. `compile_surface_clocks` computes the common support. `condition_mundo_carry` updates the inherited video conditions. Pass the returned mapping to the existing `mundo.render.sampler.sample` call. The code example and tensor conventions are in [the integration example](../examples/render/README.md).
4. Read the finished RGB separately, then apply the same time window. A nominal action label tells you what the robot was commanded to do. The generated pixels provide the evidence for what a viewer can verify. [Three-stage audit](../examples/audit/README.md)

The experimental setup used a 640×480 camera at 24 Hz and 32 diffusion steps. The terminal intervention targets a 124-frame continuation, including 34 inherited frames. This checkout contains the ST-CWM adapter and compact measurements. To synthesize any particular archived film, the scene assets, full prior state, proxy, camera, prompts, weights and seed for that job are also needed.

The manipulation cohort used the LIBERO kitchen. Furnished-home experiments used ProcTHOR environments. Obtain simulator assets from their maintainers when reproducing the respective environments. [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO) · [ProcTHOR](https://github.com/allenai/procthor)

Please cite Mundo alongside ST-CWM when using the Mundo rendering integration. The code license in the repository root applies to our original software. The LoRA model card lists Apache-2.0. Use the upstream license and model cards for the base checkpoints and any resulting outputs.
