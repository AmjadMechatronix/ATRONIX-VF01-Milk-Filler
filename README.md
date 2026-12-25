# ATRONIX VF01 — Smart Milk Filling Machine

Embedded firmware, stepper pump control, and KiCad PCB design for the **ATRONIX VF01** automated milk filling machine.

## Repository Structure
- `firmware-esp32-pro/` — ESP32 MicroPython Pro firmware (v7.2.0) and documentation
- `firmware-arduino-mega/` — Arduino Mega C++ firmware (`*.h`, `*.cpp`, `*.ino`)
- `stepper-pump-controller/` — Arduino stepper pump test and control sketches + upload scripts
- `pcb-kicad-kv3/` — KiCad schematic, PCB layout, footprints, 3D STEP model, and CNC outputs

> Compiled binary files (`.mpy`, `.bin`, `.hex`, `.elf`, `.o`) are excluded from Git tracking.

## نبذة بالعربية
منظومة **ATRONIX VF01** لتعبئة الحليب الذكية: تشمل كود المتحكم ESP32 (MicroPython)، وكود Arduino Mega، والتحكم بمضخة الستيبر، وتصميم اللوحة الإلكترونية (KiCad PCB).