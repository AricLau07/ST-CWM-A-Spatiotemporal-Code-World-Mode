"""Replay a selected velocity program in the source fixture's PyBullet dynamics."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pybullet as b
from pybullet_utils.bullet_client import BulletClient

from st_cwm.control import read_json, solve


FIXTURE = Path(__file__).resolve().parent


class FittedRoom:
    """The calibrated, collision-enabled two-bay rehearsal room (DIRECT)."""

    def __init__(self, client, observations):
        self.client = client
        self.shades = {}
        client.setTimeStep(1 / 240)
        client.setGravity(0, 0, 0)
        width, height = observations["width_m"], observations["height_m"]
        self.eye = (width / 2, height / 2, 1.16 * max(width, height))
        self.view = client.computeViewMatrix(self.eye, (width / 2, height / 2, 0), (0, 1, 0))
        self.projection = client.computeProjectionMatrixFOV(53, 640 / 480, 0.05, 30)
        self.box((width / 2, height / 2, -.055), (width / 2 + .12, height / 2 + .12, .05), 83, False)
        for center, half in [
            ((-.06, height / 2, .19), (.06, height / 2 + .12, .19)),
            ((width + .06, height / 2, .19), (.06, height / 2 + .12, .19)),
            ((width / 2, -.06, .19), (width / 2, .06, .19)),
            ((width / 2, height + .06, .19), (width / 2, .06, .19)),
        ]:
            self.box(center, half, 177)
        left_edge = 0.
        doors = observations["doors"]
        door_y = doors[0]["center_m"][1]
        for door in doors:
            x, y = door["center_m"]
            half_width = door["width_m"] / 2
            edge = x - half_width
            self.box(((left_edge + edge) / 2, y, .19), ((edge - left_edge) / 2, .06, .19), 177)
            # The acquisition fixture keeps both doors open for the entire trial.
            self.box((x, y, -1.5), (half_width, .06, .19), 119)
            left_edge = x + half_width
        self.box(((left_edge + width) / 2, door_y, .19), ((width - left_edge) / 2, .06, .19), 177)
        centers = {obj["category"]: np.round(obj["center_m"], 8) for obj in observations["objects"]}
        home = centers["blue_robot"]
        self.cylinder((*home, .007), .23, .014, 152)
        self.robot = self.cylinder((*home, .15), .18, .28, 238, mass=1)
        client.changeDynamics(self.robot, -1, linearDamping=0, angularDamping=0,
                              lateralFriction=0, restitution=0)
        for label, shade in (("magenta_landmark", 148), ("yellow_landmark", 157)):
            x, y = centers[label]
            self.cylinder((x, y, .007), .145, .014, shade)
            gate = min(doors, key=lambda d: abs(d["center_m"][0] - x))["center_m"]
            self.cylinder((gate[0], gate[1] - .35, .007), .11, .014, shade)
        self.box((width / 2, (height + door_y) / 2, .19), (.055, (height - door_y) / 2, .19), 177)

    def box(self, center, half_sizes, shade, solid=True):
        client = self.client
        collision = client.createCollisionShape(b.GEOM_BOX, halfExtents=half_sizes) if solid else -1
        visual = client.createVisualShape(b.GEOM_BOX, halfExtents=half_sizes)
        body = client.createMultiBody(0, collision, visual, center)
        self.shades[body] = shade

    def cylinder(self, center, radius, length, shade, mass=0):
        client = self.client
        collision = (client.createCollisionShape(b.GEOM_CYLINDER, radius=radius, height=length)
                     if mass else -1)
        visual = client.createVisualShape(b.GEOM_CYLINDER, radius=radius, length=length)
        body = client.createMultiBody(mass, collision, visual, center)
        self.shades[body] = shade
        return body

    def measure(self):
        pos, _ = self.client.getBasePositionAndOrientation(self.robot)
        return pos[:2], bool(self.client.getContactPoints(bodyA=self.robot))

    def geometry_proxy(self):
        result = self.client.getCameraImage(
            640, 480, self.view, self.projection, shadow=0,
            renderer=b.ER_TINY_RENDERER, flags=b.ER_SEGMENTATION_MASK_OBJECT_AND_LINKINDEX)
        ids = np.asarray(result[4], dtype=np.int32).reshape(480, 640)
        shades = np.full(max(self.shades) + 2, 55, dtype=np.uint8)
        for body, shade in self.shades.items():
            shades[body + 1] = shade
        image = shades[ids + 1]
        boundary = np.zeros_like(ids, dtype=bool)
        boundary[1:] |= ids[1:] != ids[:-1]
        boundary[:, 1:] |= ids[:, 1:] != ids[:, :-1]
        image[boundary] = 37
        return image


def replay(room, commands, proxy_frames=()):
    client = BulletClient(connection_mode=b.DIRECT)
    try:
        world = FittedRoom(client, read_json(room / "unbound_observations.json"))
        samples = [world.measure()]
        proxies = {0: world.geometry_proxy()} if 0 in proxy_frames else {}
        for i, velocity in enumerate(commands, start=1):
            for _ in range(10):
                client.resetBaseVelocity(world.robot, (*velocity, 0.), (0., 0., 0.))
                client.stepSimulation()
                samples.append(world.measure())
            if i in proxy_frames:
                proxies[i] = world.geometry_proxy()
        positions, contacts = zip(*samples)
        return np.asarray(positions), np.asarray(contacts), proxies
    finally:
        client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", type=Path, required=True)
    parser.add_argument("--scene", type=Path, default=FIXTURE / "scene.bddl")
    parser.add_argument("--room", type=Path, default=FIXTURE / "room")
    parser.add_argument("--event", choices=("blue", "amber"), default="blue")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--proxy", type=Path, help="output a single geometric instance pass as a PNG")
    output.add_argument("--proxy-frames", type=Path, help="write all 124 proxy PNGs to a new directory")
    parser.add_argument("--frame", type=int, default=60, help="display frame for the proxy (0–123)")
    args = parser.parse_args()
    if not 0 <= args.frame < 124:
        parser.error("--frame must be in the 124-frame recording")
    if (args.proxy and args.proxy.exists()) or (args.proxy_frames and args.proxy_frames.exists()):
        parser.error("Choose a new proxy output path")
    choice = solve(args.rule, args.scene, args.room)
    if not choice["solved"]:
        parser.exit(1, "No feasible reactive policy for this fixture and rule.\n")
    branch = choice["branches"][args.event]
    with np.load(args.room / branch["rehearsal"], allow_pickle=False) as saved:
        commands = saved["command"]
        if hashlib.sha256(commands.tobytes()).hexdigest() != branch["command_sha256"]:
            raise ValueError("Selected command hash does not match the rehearsal")
        frames = range(124) if args.proxy_frames else (args.frame,) if args.proxy else ()
        xy, contacts, proxies = replay(args.room, commands, frames)
        reference = saved["xy"]
        max_error = np.max(np.linalg.norm(xy - reference, axis=1))
        same_contacts = np.array_equal(contacts, saved["hits"])
        if xy.shape != (1231, 2) or max_error > 1e-8 or not same_contacts:
            raise RuntimeError(f"Replay differs: max position error {max_error} m, contacts match={same_contacts}")
    print(f"{args.event}: candidate {branch['candidate_index']}, {len(commands)} controls, "
          f"{len(xy)} samples at 240 Hz; max position error {max_error:.3g} m; all contacts match")
    if proxies:
        from PIL import Image
        destination = args.proxy_frames or args.proxy
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=destination.parent) as temp:
            stage = Path(temp) / destination.name
            if args.proxy_frames:
                stage.mkdir()
            for index, image in proxies.items():
                path = stage / f"frame_{index:03d}.png" if args.proxy_frames else stage
                Image.fromarray(image).convert("RGB").save(path, format="PNG")
            stage.rename(destination)


if __name__ == "__main__":
    main()
