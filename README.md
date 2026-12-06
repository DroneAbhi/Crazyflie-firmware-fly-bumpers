# Crazyflie PS5 DualSense Controller (`fly_bumpers`)

A feature-packed Python flight controller for the **Bitcraze Crazyflie 2.1** equipped with a **Flow Deck** and **Multi-ranger Deck**, controlled via a **PS5 DualSense controller** on macOS. Includes 360° software obstacle bumpers, Jedi force-field mode, autonomous room exploration, aerobatic stunts, haptic feedback, and layered anti-crash guardrails.

---

## Hardware & Software Requirements

* **Drone:** Bitcraze Crazyflie 2.1 / 2.1+
* **Decks Required:**
  * **Flow Deck (v1 or v2)** — for optical flow position & downward ToF altitude hold
  * **Multi-ranger Deck** — for 5-directional obstacle detection (front, back, left, right, up)
* **Radio:** Crazyradio PA / Crazyradio 2.0
* **Controller:** PlayStation 5 DualSense Wireless Controller (connected via USB-C or Bluetooth on macOS)
* **Python Packages:**
  ```bash
  pip install cflib pygame
  ```

---

## Quick Start

1. Power on your Crazyflie on a flat, level surface and wait ~2 seconds for the self-test to finish.
2. Connect your Crazyradio and PS5 DualSense controller to your Mac.
3. Update the `URI` at the top of `fly_bumpers.py` if your Crazyflie uses a custom radio address (default: `radio://0/80/2M/E7E7E7E7E7`).
4. Run the script:
   ```bash
   python3 fly_bumpers.py
   ```

---

## PS5 DualSense Controls Cheat Sheet

### Core Flight

| Button / Stick | Action |
| :--- | :--- |
| **`X`** or **Left Stick Up** | Arm motors & takeoff to a steady `0.70m` (~2.3 ft) hover |
| **Left Stick (Up / Down)** | Climb / Descend (`0.65 m/s`) |
| **Left Stick (Left / Right)** | Yaw spin (`150°/s` base) |
| **Right Stick** | Move Forward / Back / Left / Right (`0.50 m/s` base) |
| **Hold `R2` (Analog Trigger)** | **Hyper-Turbo** — smoothly scales speed up to **`1.35 m/s`** & spin rate up to **`260°/s`** with afterburner rumble |
| **`Circle`** or **Hold Left Stick Down** | Two-stage smooth landing with gentle floor touchdown |
| **`L1`** / **`Options`** / **`PS`** | Instant Emergency Stop |

### Interactive Modes & Stunts
*(Stunts require at least `1.0m` / ~3.3 ft of clear space on all sides)*

| Button | Mode / Stunt | Description |
| :--- | :--- | :--- |
| **`R1`** | **Corkscrew Bank Juke** | Pops upward, snaps sideways at `1.35 m/s` while spinning `360°`, and catches a steady hover right-side up |
| **`L2`** | **Random Surprise Stunt** | Launches a random aerobatic trick (including the **`360° Nose-In Orbit`**) |
| **D-Pad Up** | **Tornado Spiral** | Spins `420°/s` while corkscrewing upward and smoothly back down |
| **D-Pad Down** | **Yo-Yo Drop** | Climbs toward 7 ft, drops fast to `0.45m` while spinning, and catches itself |
| **D-Pad Left / Right** | **Snap Whip-Juke** | Punches sideways at `1.25 m/s` with a sharp yaw snap and rebounds back |
| **`Square`** | **Toggle Jedi Force-Field Mode** | Hands-free hover — wave your hand near any side or top (`< 0.70m`) to push the drone around the room |
| **`Triangle`** | **Toggle Autonomous Explorer** | Flies forward on its own and turns away from walls (moving any stick returns manual control) |

---

## Built-In Anti-Crash Protections

* **Zero Mid-Air Motor Cutoffs:** Motors never cut off mid-air from sudden sensor spikes; power only cuts after a full floor touchdown or an explicit E-stop.
* **7.5 ft (`2.28m`) Hard Ceiling Cap + `0.70m` Overhead Bumper:** Keeps a safe cushion below standard 10 ft ceilings and blocks takeoff if an obstacle is directly overhead.
* **360° Wall & Corner-Squeeze Bumpers (`0.65m`):** Pushes away from walls/furniture and freezes horizontal drift if boxed into a tight corner (`< 0.40m`).
* **Open-Space Stunt Guard:** Automatically aborts any stunt into a steady hover if a wall or person comes within `0.70m` or if you touch either thumbstick.
* **Controller Disconnect Auto-Land:** Automatically executes a smooth two-stage landing if the DualSense disconnects mid-flight.
