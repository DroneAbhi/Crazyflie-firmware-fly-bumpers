import time
import math
import random
import pygame
import cflib.crtp
from cflib.crazyflie import Crazyflie
from cflib.crazyflie.syncCrazyflie import SyncCrazyflie
from cflib.utils.multiranger import Multiranger

URI = 'radio://0/80/2M/E7E7E7E7E7'

# Crash-Proof Safety & Speed Settings (Tuned for 10ft Ceiling)
MAX_ALTITUDE = 2.28      # Strict 7.5 ft safety cap (2.5 ft buffer under 10ft ceiling)
MIN_ALTITUDE = 0.25      # Keep at least 10 inches off floor during normal flight
BASE_XY_SPEED = 0.50     # Smooth normal speed (m/s)
TURBO_XY_SPEED = 1.35    # R2 Hyper-Turbo top speed (m/s)
BASE_YAW_RATE = 150.0    # Normal spin rate (deg/s)
TURBO_YAW_RATE = 260.0   # R2 Hyper-Turbo spin rate (deg/s)
MAX_Z_SPEED = 0.65       # Climb/descend speed (m/s)

WALL_MIN_DIST = 0.65     # 360-degree wall bumper radius (meters)
SQUEEZE_DIST = 0.40      # Freeze drift if boxed in on opposite sides (meters)
CEIL_MIN_DIST = 0.70     # Overhead ceiling/fan bumper radius (meters)
STUNT_CLEARANCE = 1.00   # Minimum open space required on all sides to start a stunt
REPEL_SPEED = 0.42       # Bumper pushback speed (m/s)
EXPLORE_SPEED = 0.40     # Autonomous explorer cruising speed (m/s)
DEADZONE = 0.12


def apply_deadzone(val, dz=DEADZONE):
    if abs(val) < dz:
        return 0.0
    return (val - dz) / (1.0 - dz) if val > 0 else (val + dz) / (1.0 - dz)


def safe_dist(d):
    return d if (d is not None and d > 0.01) else 99.0


def pulse_rumble(joy, low=0.4, high=0.7, duration_ms=150):
    try:
        joy.rumble(low, high, duration_ms)
    except Exception:
        pass


def get_dpad(joy):
    if joy.get_numhats() > 0:
        return joy.get_hat(0)
    up = joy.get_button(11) if joy.get_numbuttons() > 11 else 0
    down = joy.get_button(12) if joy.get_numbuttons() > 12 else 0
    left = joy.get_button(13) if joy.get_numbuttons() > 13 else 0
    right = joy.get_button(14) if joy.get_numbuttons() > 14 else 0
    return (right - left, up - down)


def smooth_land(cf, mr, joy):
    print("Landing smoothly...")
    z = 0.45
    if mr.down is not None and 0.05 < mr.down < 2.5:
        z = mr.down
    while z > 0.03:
        rate = 0.35 if z > 0.20 else 0.12
        z -= rate * 0.02
        cf.commander.send_hover_setpoint(0.0, 0.0, 0.0, max(0.02, z))
        time.sleep(0.02)
        if mr.down is not None and mr.down < 0.03:
            break
    for _ in range(5):
        cf.commander.send_hover_setpoint(0.0, 0.0, 0.0, 0.01)
        time.sleep(0.02)
    cf.commander.send_stop_setpoint()
    pulse_rumble(joy, 0.3, 0.3, 120)
    print("Landed safely.")


def main():
    pygame.init()
    pygame.joystick.init()
    if pygame.joystick.get_count() == 0:
        print("No controller detected! Connect your PS5 controller first.")
        return

    joy = pygame.joystick.Joystick(0)
    joy.init()
    print(f"Connected: {joy.get_name()}")

    cflib.crtp.init_drivers()
    with SyncCrazyflie(URI, cf=Crazyflie(rw_cache='./cache')) as scf:
        cf = scf.cf
        cf.param.set_value('kalman.resetEstimation', '1')
        time.sleep(0.1)
        cf.param.set_value('kalman.resetEstimation', '0')
        time.sleep(1.5)

        with Multiranger(scf) as mr:
            flying = False
            mode = "MANUAL"
            target_z = 0.0
            last_time = time.time()

            prev_sq, prev_tr = False, False
            prev_r1, prev_l2 = False, False
            turning_until, turn_dir = 0.0, 1.0
            trick_name, trick_start, trick_base_z = None, 0.0, 0.7

            print("\n=== CRAZYFLIE CRASH-PROOF STUNT EDITION READY ===")
            print("  X / Left Stick Up : Takeoff")
            print("  Circle            : Smooth Land")
            print("  Hold R2           : Hyper-Turbo (1.35 m/s + Spin Boost)")
            print("  R1                : Right-Side-Up Corkscrew Bank Juke")
            print("  L2                : Random Surprise Stunt (incl. 360 Orbit)")
            print("  D-Pad             : Up=Tornado | Down=Yo-Yo | Left/Right=Whip")
            print("  Square / Triangle : Jedi Mode / Autonomous Explorer")
            print("  L1 / Options      : Emergency Stop\n")

            try:
                while True:
                    now = time.time()
                    dt = now - last_time
                    last_time = now

                    pygame.event.pump()
                    if pygame.joystick.get_count() == 0:
                        print("Controller disconnected! Auto-landing...")
                        if flying:
                            smooth_land(cf, mr, joy)
                        break

                    lx = apply_deadzone(joy.get_axis(0))
                    ly = apply_deadzone(-joy.get_axis(1))
                    rx = apply_deadzone(joy.get_axis(2))
                    ry = apply_deadzone(-joy.get_axis(3))

                    l2_raw = joy.get_axis(4) if joy.get_numaxes() > 4 else -1.0
                    r2_raw = joy.get_axis(5) if joy.get_numaxes() > 5 else -1.0
                    btn_l2 = l2_raw > 0.5
                    turbo = max(0.0, min(1.0, (r2_raw + 1.0) / 2.0))
                    hat_x, hat_y = get_dpad(joy)

                    btn_x = joy.get_button(0)
                    btn_circle = joy.get_button(1)
                    btn_square = joy.get_button(2) if joy.get_numbuttons() > 2 else False
                    btn_triangle = joy.get_button(3) if joy.get_numbuttons() > 3 else False

                    # macOS SDL: L1=9, R1=10 (fallback 4, 5 on Linux/Windows), Options=6, PS=5
                    btn_r1 = (joy.get_button(10) if joy.get_numbuttons() > 10 else
                              (joy.get_button(5) if joy.get_numbuttons() > 5 else False))
                    estop = any(joy.get_button(b) for b in (4, 6, 9) if b < joy.get_numbuttons())

                    if estop:
                        print("EMERGENCY STOP!")
                        cf.commander.send_stop_setpoint()
                        pulse_rumble(joy, 1.0, 1.0, 400)
                        flying, mode, trick_name, target_z = False, "MANUAL", None, 0.0
                        time.sleep(0.5)
                        continue

                    d_front = safe_dist(mr.front)
                    d_back = safe_dist(mr.back)
                    d_left = safe_dist(mr.left)
                    d_right = safe_dist(mr.right)
                    d_up = safe_dist(mr.up)

                    # SAFE TAKEOFF (Blocked if ceiling/hand is directly above)
                    if not flying and (btn_x or ly > 0.35):
                        if d_up < 0.80:
                            print("Takeoff blocked: obstacle overhead!")
                            pulse_rumble(joy, 0.8, 0.2, 200)
                            time.sleep(0.3)
                            continue
                        print("Arming & taking off...")
                        try:
                            cf.platform.send_arming_request(True)
                        except Exception:
                            pass
                        cf.commander.send_setpoint(0, 0, 0, 0)
                        time.sleep(0.05)
                        flying, mode, target_z = True, "MANUAL", 0.70
                        pulse_rumble(joy, 0.2, 0.5, 150)

                    # SMOOTH LANDING (Circle or holding Left Stick all the way down near floor)
                    manual_touchdown = (ly < -0.75 and target_z <= MIN_ALTITUDE + 0.03 and
                                        mr.down is not None and mr.down < 0.30)
                    if flying and (btn_circle or manual_touchdown):
                        trick_name = None
                        smooth_land(cf, mr, joy)
                        flying, mode, target_z = False, "MANUAL", 0.0
                        time.sleep(0.3)
                        continue

                    if flying:
                        # Mode Toggles
                        if btn_square and not prev_sq:
                            mode = "JEDI" if mode != "JEDI" else "MANUAL"
                            trick_name = None
                            print(f"Mode: {mode}")
                            pulse_rumble(joy, 0.5, 0.8, 200)
                        if btn_triangle and not prev_tr:
                            mode = "EXPLORE" if mode != "EXPLORE" else "MANUAL"
                            trick_name, turning_until = None, 0.0
                            print(f"Mode: {mode}")
                            pulse_rumble(joy, 0.8, 0.5, 200)
                        prev_sq, prev_tr = btn_square, btn_triangle

                        # Stunt Triggers (Requires >= 1.0m clearance on all sides & ceiling)
                        requested_trick = None
                        if btn_r1 and not prev_r1:
                            requested_trick = "CORKSCREW"
                        elif btn_l2 and not prev_l2:
                            requested_trick = random.choice(["CORKSCREW", "ORBIT_360", "TORNADO", "YO_YO_DROP", "WHIP_LEFT", "WHIP_RIGHT"])
                        elif trick_name is None and (hat_x != 0 or hat_y != 0):
                            requested_trick = {(0, 1): "TORNADO", (0, -1): "YO_YO_DROP", (-1, 0): "WHIP_LEFT", (1, 0): "WHIP_RIGHT"}.get((hat_x, hat_y))

                        prev_r1, prev_l2 = btn_r1, btn_l2

                        if requested_trick and trick_name is None:
                            if min(d_front, d_back, d_left, d_right, d_up) >= STUNT_CLEARANCE:
                                trick_name, trick_start, trick_base_z = requested_trick, now, target_z
                                print(f"STUNT: {trick_name}!")
                                pulse_rumble(joy, 0.7, 0.9, 250)
                            else:
                                print("Stunt blocked: need >= 1.0m open space!")
                                pulse_rumble(joy, 0.6, 0.2, 150)

                        bumper = False

                        # EXECUTE ACTIVE STUNT
                        if trick_name is not None:
                            t = now - trick_start
                            if max(abs(lx), abs(ly), abs(rx), abs(ry)) > 0.25:
                                trick_name = None
                            elif min(d_front, d_back, d_left, d_right, d_up) < 0.70:
                                print("Stunt aborted (obstacle within 0.70m)!")
                                trick_name = None
                            elif trick_name == "CORKSCREW":
                                # Right-side-up banked whip + 360 spin + vertical pop
                                if t < 0.45:
                                    vx, vy, yawrate = 0.0, 1.35, 420.0
                                    target_z = min(MAX_ALTITUDE, trick_base_z + 0.35 * (t / 0.45))
                                elif t < 0.95:
                                    vx, vy, yawrate = 0.0, -1.10, 420.0
                                    target_z = max(MIN_ALTITUDE, trick_base_z)
                                else:
                                    target_z, trick_name = trick_base_z, None
                            elif trick_name == "ORBIT_360":
                                if t < 3.2:
                                    w = (2 * math.pi) / 3.2
                                    vx = 0.65 * math.sin(w * t)
                                    vy = 0.65 * math.cos(w * t)
                                    yawrate = 360.0 / 3.2
                                else:
                                    trick_name = None
                            elif trick_name == "TORNADO":
                                if t < 2.5:
                                    vx, vy, yawrate = 0.0, 0.0, 420.0
                                    climb = math.sin((t / 2.5) * math.pi) * 0.75
                                    target_z = min(MAX_ALTITUDE, trick_base_z + climb)
                                else:
                                    target_z, trick_name = trick_base_z, None
                            elif trick_name == "YO_YO_DROP":
                                if t < 1.0:
                                    vx, vy, yawrate = 0.0, 0.0, 140.0
                                    target_z = min(MAX_ALTITUDE, trick_base_z + 0.95 * (t / 1.0))
                                elif t < 1.9:
                                    vx, vy, yawrate = 0.0, 0.0, -280.0
                                    target_z = max(0.45, target_z - 1.35 * dt)
                                elif t < 2.4:
                                    vx, vy, yawrate = 0.0, 0.0, 0.0
                                    target_z = trick_base_z
                                else:
                                    trick_name = None
                            elif trick_name in ("WHIP_LEFT", "WHIP_RIGHT"):
                                sign = 1.0 if trick_name == "WHIP_LEFT" else -1.0
                                if t < 0.32:
                                    vx, vy, yawrate = 0.0, sign * 1.25, sign * 260.0
                                elif t < 0.68:
                                    vx, vy, yawrate = 0.0, -sign * 0.95, -sign * 230.0
                                else:
                                    trick_name = None

                        # NORMAL FLIGHT MODES
                        if trick_name is None:
                            if mode == "MANUAL":
                                max_xy = BASE_XY_SPEED + turbo * (TURBO_XY_SPEED - BASE_XY_SPEED)
                                max_yaw = BASE_YAW_RATE + turbo * (TURBO_YAW_RATE - BASE_YAW_RATE)
                                target_z += ly * MAX_Z_SPEED * dt
                                vx = ry * max_xy
                                vy = -rx * max_xy
                                yawrate = lx * max_yaw
                                if turbo > 0.25:
                                    pulse_rumble(joy, 0.1 * turbo, 0.35 * turbo, 40)

                            elif mode == "JEDI":
                                vx, vy, yawrate = 0.0, 0.0, 0.0
                                r = 0.70
                                if d_front < r:
                                    vx -= REPEL_SPEED * (1.0 - d_front / r) * 1.8
                                    bumper = True
                                if d_back < r:
                                    vx += REPEL_SPEED * (1.0 - d_back / r) * 1.8
                                    bumper = True
                                if d_left < r:
                                    vy -= REPEL_SPEED * (1.0 - d_left / r) * 1.8
                                    bumper = True
                                if d_right < r:
                                    vy += REPEL_SPEED * (1.0 - d_right / r) * 1.8
                                    bumper = True
                                if d_up < r:
                                    target_z -= 0.45 * dt
                                    bumper = True
                                elif target_z < 0.85:
                                    target_z += 0.15 * dt

                            elif mode == "EXPLORE":
                                if max(abs(lx), abs(ly), abs(rx), abs(ry)) > 0.2:
                                    mode = "MANUAL"
                                    print("Mode: MANUAL")
                                    continue
                                vx, vy, yawrate = 0.0, 0.0, 0.0
                                if now < turning_until:
                                    yawrate = turn_dir * 95.0
                                    if d_front < 0.55:
                                        vx = -0.20
                                elif d_front < 0.75:
                                    turn_dir = 1.0 if d_right > d_left else -1.0
                                    turning_until = now + random.uniform(0.7, 1.3)
                                    bumper = True
                                else:
                                    vx = EXPLORE_SPEED
                                    vy = -0.18 if d_left < 0.55 else (0.18 if d_right < 0.55 else 0.0)

                        # GLOBAL 360-DEGREE ANTI-CRASH FORCEFIELD (Active in ALL modes & stunts)
                        if d_front < SQUEEZE_DIST and d_back < SQUEEZE_DIST:
                            vx = 0.0
                            bumper = True
                        else:
                            if d_front < WALL_MIN_DIST:
                                vx = min(vx, -REPEL_SPEED if d_front < WALL_MIN_DIST * 0.75 else 0.0)
                                bumper = True
                            if d_back < WALL_MIN_DIST:
                                vx = max(vx, REPEL_SPEED if d_back < WALL_MIN_DIST * 0.75 else 0.0)
                                bumper = True

                        if d_left < SQUEEZE_DIST and d_right < SQUEEZE_DIST:
                            vy = 0.0
                            bumper = True
                        else:
                            if d_left < WALL_MIN_DIST:
                                vy = min(vy, -REPEL_SPEED if d_left < WALL_MIN_DIST * 0.75 else 0.0)
                                bumper = True
                            if d_right < WALL_MIN_DIST:
                                vy = max(vy, REPEL_SPEED if d_right < WALL_MIN_DIST * 0.75 else 0.0)
                                bumper = True

                        if d_up < CEIL_MIN_DIST:
                            target_z -= 0.35 * dt
                            bumper = True

                        target_z = max(MIN_ALTITUDE, min(MAX_ALTITUDE, target_z))

                        if bumper:
                            pulse_rumble(joy, 0.2, 0.45, 60)

                        cf.commander.send_hover_setpoint(vx, vy, yawrate, target_z)
                    else:
                        cf.commander.send_stop_setpoint()

                    time.sleep(0.02)

            except KeyboardInterrupt:
                print("\nStopping motors...")
                cf.commander.send_stop_setpoint()


if __name__ == '__main__':
    main()
