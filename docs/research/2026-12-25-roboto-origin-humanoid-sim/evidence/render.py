"""Videos and stills of the measured runs. Usage: render.py walk|getup|wrong OUT_DIR

Needs MUJOCO_GL=egl (or osmesa) on a machine without a screen, and ffmpeg."""
import subprocess
import sys
from pathlib import Path

import mujoco
import numpy as np

from getup import getup
from rpo_runner import MJCF, Robot

W, H, FPS = 960, 540, 25


def scene_model():
    """The published robot and floor, with lighter colours for the camera only."""
    s = mujoco.MjSpec.from_file(str(MJCF))
    s.texture("texplane").rgb1 = [.86, .84, .80]
    s.texture("texplane").rgb2 = [.78, .76, .72]
    s.texture("texplane").markrgb = [.95, .94, .92]
    sky = s.texture("skybox") if any(t.name == "skybox" for t in s.textures) else s.textures[0]
    sky.rgb1, sky.rgb2 = [.98, .97, .95], [.80, .86, .90]
    # One key light that follows the robot, so its shadow never leaves the picture.
    for light in list(s.lights):
        s.delete(light)
    s.body("base_link").add_light(name="key", type=mujoco.mjtLightType.mjLIGHT_SPOT, castshadow=True,
                                  mode=mujoco.mjtCamLight.mjCAMLIGHT_TRACK, pos=[1.4, -2, 4.5], dir=[-.32, .45, -1.1],
                                  cutoff=50, exponent=1, attenuation=[1, 0, 0],
                                  diffuse=[.75, .74, .72], specular=[.15, .15, .15])
    s.visual.headlight.ambient = [.38, .38, .40]
    s.visual.headlight.diffuse = [.35, .35, .36]
    s.visual.quality.shadowsize = 2048
    return s.compile()


class Film:
    def __init__(self, path, model):
        self.r = mujoco.Renderer(model, H, W)
        self.cam = mujoco.MjvCamera()
        self.cam.distance, self.cam.azimuth, self.cam.elevation = 2.1, 125, -10
        self.at = None
        self.p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "25", "-preset", "slow", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
        self.n = 0

    def shoot(self, robot):
        self.n += 1
        if self.n % 2:
            return
        p = robot.data.qpos[:3]
        goal = np.array([p[0], p[1], 0.55])
        self.at = goal if self.at is None else self.at + 0.15 * (goal - self.at)
        self.cam.lookat[:] = self.at
        self.r.update_scene(robot.data, self.cam)
        self.p.stdin.write(self.r.render().tobytes())

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        self.r.close()


def main(kind, out):
    model = scene_model()
    film = Film(out / f"roboto-origin-{kind}.mp4", model)
    if kind == "getup":
        n = 0

        def on(r, phase):
            nonlocal n
            n += 1
            if n <= 600:
                film.shoot(r)
        import getup as g
        g.Robot = lambda: Robot(model=model)
        print(g.getup(0, on))
    else:
        r = Robot(model=model)
        if kind == "wrong":
            r.p2j = np.arange(23)
        r.reset(0)
        parts = [(2, 0), (8, .5), (2, 0)] if kind == "walk" else [(2, 0), (2, .5)]
        for s, v in parts:
            for _ in range(s * 50):
                r.act(np.array([v, 0, 0]))
                r.physics()
                film.shoot(r)
        print(kind, "ended at", np.round(r.data.qpos[:3], 2))
    film.close()


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    main(sys.argv[1], out)
